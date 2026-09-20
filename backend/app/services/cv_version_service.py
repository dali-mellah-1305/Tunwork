"""Historique de versions d'un CV : instantanes chaines, Annuler / Retablir.

Regle absolue : aucune action ne mute une version existante. Toute
modification insere une nouvelle version dans `cv_versions`, puis deplace
`cvs.current_version_id`. `Annuler` se contente de repositionner ce pointeur
sur `parent_id` et de reecrire le contenu du CV depuis l'instantane - aucun
appel IA n'est jamais rejoue.

Ordre d'ecriture volontaire : la version est inseree AVANT que le pointeur ne
bouge. Le deploiement n'etant pas garanti en replica set, les transactions
Mongo ne sont pas disponibles partout ; en cas d'interruption entre les deux
ecritures, une version orpheline est sans consequence (elle sera purgee),
alors qu'un pointeur vers une version inexistante casserait l'historique.
"""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.database import Database

from app.models_mongo.cv import Cv
from app.models_mongo.cv_version import CvVersion

# Champs d'identite / de service : ne font pas partie du contenu versionne.
# `updated_at` en fait partie : restaurer une version ne doit pas restaurer
# la date de modification, qui repasse a "maintenant".
_META_FIELDS = frozenset(
    {"_id", "user_id", "created_at", "updated_at", "current_version_id", "redo_version_id"}
)

# Nombre de versions non epinglees conservees par CV (purge FIFO au-dela).
MAX_VERSIONS_PER_CV = 20


class VersionError(Exception):
    """Erreur metier liee a l'historique de versions."""


class VersionNotFoundError(VersionError):
    """La version demandee n'existe pas ou n'appartient pas a ce CV."""


class NothingToUndoError(VersionError):
    """Aucune version anterieure : il n'y a rien a annuler."""


class NothingToRedoError(VersionError):
    """Aucune version n'a ete annulee : il n'y a rien a retablir."""


def parse_version_id(raw: str) -> ObjectId:
    try:
        return ObjectId(raw)
    except (InvalidId, TypeError):
        raise VersionNotFoundError(raw)


def snapshot_of(document: Dict[str, Any]) -> Dict[str, Any]:
    """Extrait le contenu versionnable d'un document CV (tout sauf les champs de service)."""
    return {key: value for key, value in document.items() if key not in _META_FIELDS}


def content_hash(snapshot: Dict[str, Any]) -> str:
    """Empreinte stable du contenu, utilisee comme cle de cache de l'audit."""
    payload = json.dumps(snapshot, sort_keys=True, default=str, ensure_ascii=False)
    return "sha256:{0}".format(hashlib.sha256(payload.encode("utf-8")).hexdigest())


def _raw_cv(db: Database, cv_id: int) -> Dict[str, Any]:
    document = db.cvs.find_one({"_id": cv_id})
    if document is None:
        raise VersionError("CV {0} introuvable.".format(cv_id))
    return document


def _insert_version(
    db: Database,
    cv_id: int,
    snapshot: Dict[str, Any],
    source: str,
    label: Optional[str],
    parent_id: Optional[ObjectId],
) -> ObjectId:
    document = {
        "cv_id": cv_id,
        "parent_id": parent_id,
        "label": label,
        "source": source,
        "pinned": False,
        "content_hash": content_hash(snapshot),
        "snapshot": snapshot,
        "created_at": datetime.now(timezone.utc),
    }
    return db.cv_versions.insert_one(document).inserted_id


def _ensure_baseline(db: Database, document: Dict[str, Any]) -> Optional[ObjectId]:
    """Garantit qu'une version de depart existe avant la premiere modification.

    Sans cela, la toute premiere action IA sur un CV ne serait pas annulable :
    il n'y aurait aucune version anterieure vers laquelle revenir. La ligne de
    base porte `parent_id: None` et `source: "generation"`.
    """
    current = document.get("current_version_id")
    if current is not None:
        return current

    baseline = _insert_version(
        db,
        document["_id"],
        snapshot_of(document),
        source="generation",
        label="Version initiale",
        parent_id=None,
    )
    db.cvs.update_one({"_id": document["_id"]}, {"$set": {"current_version_id": baseline}})
    return baseline


def record_change(
    db: Database,
    cv_id: int,
    source: str,
    label: Optional[str] = None,
) -> CvVersion:
    """Enregistre l'etat COURANT du CV comme nouvelle version de la chaine.

    A appeler APRES avoir ecrit les modifications dans `cvs`. Cree au besoin
    la version de depart depuis l'etat d'avant (voir `_ensure_baseline`) -
    l'appelant doit donc appeler `begin_change` avant d'ecrire.
    """
    document = _raw_cv(db, cv_id)
    parent_id = document.get("current_version_id")
    version_id = _insert_version(db, cv_id, snapshot_of(document), source, label, parent_id)

    db.cvs.update_one(
        {"_id": cv_id},
        {"$set": {"current_version_id": version_id, "redo_version_id": None}},
    )
    _purge(db, cv_id)
    return get_version(db, cv_id, version_id)


def begin_change(db: Database, cv_id: int) -> None:
    """Fige l'etat d'avant modification, pour qu'il reste annulable.

    A appeler AVANT d'ecrire dans `cvs`. Sans effet si une chaine existe deja.
    """
    _ensure_baseline(db, _raw_cv(db, cv_id))


def list_versions(db: Database, cv_id: int) -> List[CvVersion]:
    """Historique du plus recent au plus ancien (instantanes inclus : usage interne).

    Tri secondaire sur `_id` : deux versions inserees dans la meme requete
    (ex. `begin_change` puis `record_change`) peuvent partager un `created_at`
    identique a la resolution effective de l'horloge. `_id` (ObjectId) encode
    un compteur strictement croissant a l'insertion et depage l'egalite de
    facon stable, sans dependre de la resolution de l'horloge systeme.
    """
    cursor = db.cv_versions.find({"cv_id": cv_id}).sort([("created_at", -1), ("_id", -1)])
    return [CvVersion.from_document(document) for document in cursor]


def get_version(db: Database, cv_id: int, version_id: ObjectId) -> CvVersion:
    document = db.cv_versions.find_one({"_id": version_id, "cv_id": cv_id})
    if document is None:
        raise VersionNotFoundError(version_id)
    return CvVersion.from_document(document)


def _apply_snapshot(db: Database, cv_id: int, version: CvVersion, redo_id: Optional[ObjectId]) -> Cv:
    updates = dict(version.snapshot)
    updates["updated_at"] = datetime.now(timezone.utc)
    updates["current_version_id"] = version.id
    updates["redo_version_id"] = redo_id
    # A newly introduced field must disappear when restoring an older snapshot.
    # $set alone kept generated fields that did not exist in the baseline.
    current_content = snapshot_of(_raw_cv(db, cv_id))
    removed = {key: "" for key in current_content if key not in version.snapshot}
    mutation = {"$set": updates}
    if removed:
        mutation["$unset"] = removed
    db.cvs.update_one({"_id": cv_id}, mutation)
    return Cv.from_document(_raw_cv(db, cv_id))


def restore(db: Database, cv_id: int, version_id: ObjectId) -> Cv:
    """Restaure une version arbitraire de l'historique (remet le CV dans cet etat)."""
    version = get_version(db, cv_id, version_id)
    return _apply_snapshot(db, cv_id, version, redo_id=None)


def undo(db: Database, cv_id: int) -> Cv:
    """Revient a la version precedente. Memorise celle que l'on quitte pour `redo`."""
    document = _raw_cv(db, cv_id)
    current_id = document.get("current_version_id")
    if current_id is None:
        raise NothingToUndoError(cv_id)

    current = get_version(db, cv_id, current_id)
    if current.parent_id is None:
        raise NothingToUndoError(cv_id)

    parent = get_version(db, cv_id, current.parent_id)
    return _apply_snapshot(db, cv_id, parent, redo_id=current.id)


def redo(db: Database, cv_id: int) -> Cv:
    """Retablit la version quittee par le dernier `undo` (un seul cran, cf. `redo_version_id`)."""
    document = _raw_cv(db, cv_id)
    redo_id = document.get("redo_version_id")
    if redo_id is None:
        raise NothingToRedoError(cv_id)

    version = get_version(db, cv_id, redo_id)
    return _apply_snapshot(db, cv_id, version, redo_id=None)


def can_undo(db: Database, cv_id: int) -> bool:
    document = _raw_cv(db, cv_id)
    current_id = document.get("current_version_id")
    if current_id is None:
        return False
    version = db.cv_versions.find_one({"_id": current_id, "cv_id": cv_id}, {"parent_id": 1})
    return bool(version and version.get("parent_id") is not None)


def can_redo(db: Database, cv_id: int) -> bool:
    return _raw_cv(db, cv_id).get("redo_version_id") is not None


def set_pinned(db: Database, cv_id: int, version_id: ObjectId, pinned: bool) -> CvVersion:
    """Epingle une version pour la soustraire a la purge FIFO."""
    get_version(db, cv_id, version_id)
    db.cv_versions.update_one({"_id": version_id, "cv_id": cv_id}, {"$set": {"pinned": pinned}})
    return get_version(db, cv_id, version_id)


def _purge(db: Database, cv_id: int) -> None:
    """Purge FIFO des versions non epinglees au-dela de `MAX_VERSIONS_PER_CV`.

    Ne supprime jamais la version courante ni celle memorisee pour `redo`,
    meme si elles sortent de la fenetre : cela casserait l'historique en cours
    d'utilisation. Les enfants d'une version purgee sont re-chaines sur son
    propre parent, pour ne jamais laisser un `parent_id` pendant.
    """
    document = _raw_cv(db, cv_id)
    protected = {document.get("current_version_id"), document.get("redo_version_id")}

    keepable = list(
        db.cv_versions.find({"cv_id": cv_id, "pinned": False}, {"parent_id": 1}).sort("created_at", -1)
    )
    surplus = [row for row in keepable[MAX_VERSIONS_PER_CV:] if row["_id"] not in protected]
    for row in surplus:
        db.cv_versions.update_many(
            {"cv_id": cv_id, "parent_id": row["_id"]},
            {"$set": {"parent_id": row.get("parent_id")}},
        )
        db.cv_versions.delete_one({"_id": row["_id"]})
