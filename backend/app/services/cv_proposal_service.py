"""Propositions de modification : validation anti-invention, puis application.

Chemin d'ecriture UNIQUE pour toutes les actions d'amelioration du CV
(Contenu, Forme, Erreurs eliminatoires) : un seul validateur, un seul format,
une seule facon de creer une version. Les boutons different par la maniere de
PRODUIRE les propositions, jamais par la maniere de les appliquer.

Deux garde-fous independants, dans cet ordre :

1. `before` litteral (le plus important) - la valeur actuelle du chemin doit
   correspondre exactement a ce que la proposition dit remplacer. Cela couvre
   deux risques d'un coup : une proposition batie sur un contexte hallucine,
   et une proposition devenue obsolete parce que le CV a change entre sa
   generation et son application. C'est aussi ce qui rend inutile un
   identifiant stable par element (voir `cv_targets`).

2. Comparaison `after` / `before` - aucun chiffre, aucune date, aucune entite
   nommee nouvelle. Ne jamais se reposer sur le prompt seul : un modele qui
   invente malgre la consigne doit etre arrete ici.

Une proposition en violation n'est pas silencieusement corrigee : elle est
marquee bloquee avec son motif, reste visible, et n'est pas appliquable.
"""

import logging
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from pymongo.database import Database

from app.models_mongo.cv import Cv
from app.services import cv_targets, cv_version_service

logger = logging.getLogger("tunwork.proposals")

# Un nombre : entier ou decimal, avec separateurs de milliers eventuels
# (espace, espace insecable, apostrophe) que l'on neutralise avant comparaison.
_NUMBER_RE = re.compile(r"\d[\d  '’ ]*(?:[.,]\d+)?")

# Une date explicite : 03/2024, 12-03-2024, 2024-03, ou une annee sur 4 chiffres.
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{1,2}[/.-]\d{4}|\d{4}[/.-]\d{1,2}|(?:19|20)\d{2})\b"
)

_WORD_RE = re.compile(r"[^\W\d_][\w'’\-]*", re.UNICODE)

# Un mot capitalise precede de l'un de ces caracteres ouvre une phrase : sa
# majuscule est grammaticale, pas un nom propre.
_SENTENCE_OPENERS = frozenset(".!?:;\n\r\t•-–—…\"'()[]/")


def _strip_accents(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFD", value) if unicodedata.category(char) != "Mn"
    )


def _normalize_token(value: str) -> str:
    return _strip_accents(value).casefold()


def _as_text(value: Any) -> str:
    """Aplati une valeur de chemin (texte, liste de puces, objet) en texte comparable."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return "\n".join(_as_text(item) for item in value)
    if isinstance(value, dict):
        return "\n".join("{0}: {1}".format(key, _as_text(item)) for key, item in sorted(value.items()))
    return str(value)


def _numbers(text: str) -> Set[str]:
    found: Set[str] = set()
    for match in _NUMBER_RE.finditer(text):
        raw = match.group(0)
        cleaned = re.sub(r"[  '’ ]", "", raw).replace(",", ".").rstrip(".")
        if cleaned:
            found.add(cleaned)
    return found


def _dates(text: str) -> Set[str]:
    return {match.group(0).replace(".", "/").replace("-", "/") for match in _DATE_RE.finditer(text)}


def collect_corpus(document: Dict[str, Any]) -> Set[str]:
    """Vocabulaire de TOUT le CV : tout mot deja ecrit quelque part par le candidat.

    Sert de reference au controle d'entites nommees : une entreprise, une
    technologie ou une ecole citee dans une reformulation doit exister
    ailleurs dans le CV. On ratisse le document entier (et pas seulement le
    champ reformule) car une reformulation peut legitimement rappeler une
    technologie mentionnee dans la section Competences.
    """
    tokens: Set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, str):
            for match in _WORD_RE.finditer(value):
                tokens.add(_normalize_token(match.group(0)))
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(document)
    return tokens


def _new_entities(before: str, after: str, corpus: Set[str]) -> List[str]:
    """Noms propres et acronymes presents dans `after` mais nulle part dans le CV."""
    known = set(corpus)
    for match in _WORD_RE.finditer(before):
        known.add(_normalize_token(match.group(0)))

    unknown: List[str] = []
    for match in _WORD_RE.finditer(after):
        token = match.group(0)
        if len(token) < 2 or not token[0].isupper():
            continue

        # Majuscule de debut de phrase : grammaticale, pas un nom propre.
        preceding = after[: match.start()].rstrip("  ")
        if not preceding or preceding[-1] in _SENTENCE_OPENERS:
            continue

        if _normalize_token(token) not in known:
            unknown.append(token)

    # Dedoublonne en conservant l'ordre d'apparition.
    return list(dict.fromkeys(unknown))


def validate(
    document: Dict[str, Any],
    target: str,
    before: Any,
    after: Any,
    corpus: Optional[Set[str]] = None,
) -> List[str]:
    """Retourne la liste des motifs de blocage. Liste vide = proposition sure."""
    reasons: List[str] = []

    if not cv_targets.is_supported(target):
        return ['Chemin non modifiable : "{0}".'.format(target)]

    # 1. Le chemin doit exister et son contenu actuel correspondre a `before`.
    try:
        current = cv_targets.read_target(document, target)
    except cv_targets.TargetError as error:
        return [str(error)]

    if _as_text(current).strip() != _as_text(before).strip():
        reasons.append(
            "Le contenu actuel de ce champ ne correspond plus à la version analysée "
            "(il a été modifié entre-temps)."
        )
        # Inutile de comparer plus loin : la base de comparaison n'est pas fiable.
        return reasons

    # `design_settings` ne contient pas de prose : les controles textuels
    # ci-dessous n'ont pas d'objet.
    if target == "design_settings":
        return reasons

    before_text = _as_text(before)
    after_text = _as_text(after)

    # 2. Aucun chiffre nouveau.
    invented_numbers = sorted(_numbers(after_text) - _numbers(before_text))
    if invented_numbers:
        reasons.append("Chiffre(s) absent(s) de votre CV : {0}.".format(", ".join(invented_numbers)))

    # 3. Ensemble des dates strictement inchange.
    before_dates, after_dates = _dates(before_text), _dates(after_text)
    if before_dates != after_dates:
        changed = sorted(after_dates.symmetric_difference(before_dates))
        reasons.append("Date(s) modifiée(s) ou ajoutée(s) : {0}.".format(", ".join(changed)))

    # 4. Aucune entite nommee nouvelle (entreprise, ecole, technologie...).
    invented = _new_entities(before_text, after_text, corpus if corpus is not None else collect_corpus(document))
    if invented:
        reasons.append("Élément(s) introuvable(s) dans votre CV : {0}.".format(", ".join(invented)))

    return reasons


def invented_facts(before: str, after: str) -> List[str]:
    """Motifs de blocage d'une reecriture de texte libre, sans document CV.

    Reutilise les memes controles que `validate` (chiffres, dates, entites
    nommees), avec pour seule reference le texte d'origine.
    """
    reasons: List[str] = []
    numbers = sorted(_numbers(after) - _numbers(before))
    if numbers:
        reasons.append("Chiffre(s) absent(s) du texte : {0}.".format(", ".join(numbers)))
    if _dates(before) != _dates(after):
        reasons.append("Date(s) modifiée(s) ou ajoutée(s).")
    entities = _new_entities(before, after, set())
    if entities:
        reasons.append("Élément(s) absent(s) du texte : {0}.".format(", ".join(entities)))
    return reasons


class CheckedProposal:
    """Une proposition accompagnee du verdict du validateur."""

    def __init__(self, proposal: Dict[str, Any], reasons: Sequence[str], section_label: Optional[str]):
        self.proposal = proposal
        self.reasons = list(reasons)
        self.section_label = section_label

    @property
    def id(self) -> str:
        return self.proposal["id"]

    @property
    def blocked(self) -> bool:
        return bool(self.reasons)


def check_all(document: Dict[str, Any], proposals: Iterable[Dict[str, Any]]) -> List[CheckedProposal]:
    """Valide un lot de propositions contre l'etat actuel du CV."""
    corpus = collect_corpus(document)
    checked: List[CheckedProposal] = []

    for proposal in proposals:
        target = proposal["target"]
        reasons = validate(document, target, proposal.get("before"), proposal.get("after"), corpus)
        if reasons:
            # Signal le plus utile pour ajuster les prompts : on trace le motif
            # et le chemin, jamais le contenu du CV.
            logger.warning(
                "proposal_blocked cv=%s target=%s reasons=%s",
                document.get("_id"),
                target,
                " | ".join(reasons),
            )
        checked.append(
            CheckedProposal(proposal, reasons, proposal.get("section_label") or cv_targets.label_for(document, target))
        )

    return checked


def apply_proposals(
    db: Database,
    cv_id: int,
    proposals: Sequence[Dict[str, Any]],
    selected_ids: Sequence[str],
    source: str,
    label: Optional[str] = None,
) -> Tuple[Cv, List[CheckedProposal], List[CheckedProposal]]:
    """Applique les propositions selectionnees en UNE seule nouvelle version.

    Retourne `(cv, appliquees, rejetees)`. Rien n'est ecrit si aucune
    proposition ne passe la validation - inutile de creer une version
    identique a la precedente.
    """
    selected = set(selected_ids)
    document = db.cvs.find_one({"_id": cv_id})
    if document is None:
        raise cv_version_service.VersionError("CV {0} introuvable.".format(cv_id))

    checked = check_all(document, [item for item in proposals if item["id"] in selected])
    applicable = [item for item in checked if not item.blocked]
    rejected = [item for item in checked if item.blocked]

    if not applicable:
        return Cv.from_document(document), [], rejected

    # Fige l'etat d'avant AVANT toute ecriture, pour qu'il reste annulable.
    cv_version_service.begin_change(db, cv_id)

    working = dict(document)
    applied: List[CheckedProposal] = []
    for item in applicable:
        try:
            cv_targets.write_target(working, item.proposal["target"], item.proposal["after"])
            applied.append(item)
        except cv_targets.TargetError as error:
            item.reasons.append(str(error))
            rejected.append(item)

    if not applied:
        return Cv.from_document(document), [], rejected

    updates = cv_version_service.snapshot_of(working)
    db.cvs.update_one({"_id": cv_id}, {"$set": updates})

    effective_label = label or "{0} modification(s) appliquée(s)".format(len(applied))
    cv_version_service.record_change(db, cv_id, source=source, label=effective_label)

    refreshed = db.cvs.find_one({"_id": cv_id})
    return Cv.from_document(refreshed), applied, rejected


def diff_versions(before: Dict[str, Any], after: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Compare deux instantanes, chemin par chemin. Utilise par « Comparer les versions »."""
    targets = list(dict.fromkeys(cv_targets.supported_targets(before) + cv_targets.supported_targets(after)))
    changes: List[Dict[str, Any]] = []

    for target in targets:
        try:
            old = cv_targets.read_target(before, target)
        except cv_targets.TargetError:
            old = None
        try:
            new = cv_targets.read_target(after, target)
        except cv_targets.TargetError:
            new = None

        if _as_text(old) != _as_text(new):
            changes.append(
                {
                    "target": target,
                    "section_label": cv_targets.label_for(after, target) or cv_targets.label_for(before, target),
                    "before": old,
                    "after": new,
                }
            )

    return changes
