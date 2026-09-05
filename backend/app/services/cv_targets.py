"""Grammaire des chemins (`target`) designant un champ modifiable d'un CV.

Seule implementation de cette grammaire : les propositions (`cv_proposal_service`)
et les prompts IA (`services/ai/service.py::_content_for_targets`) la
partagent, le frontend se contente d'afficher `before`/`after` sans la
reinterpreter - l'application effective reste toujours serveur.

Pourquoi cette grammaire plutot que du JSON Pointer (`/experiences/0/...`) :
le projet adresse deja ses champs sous cette forme dans les prompts IA. En
introduire une seconde obligerait a traduire dans les deux sens a chaque
aller-retour.

Adressage par POSITION et non par identifiant : les sections repetables
n'ont volontairement pas d'identite de ligne en base (voir
`models_mongo/cv.py`), elles sont remplacees en bloc a chaque sauvegarde et
`order_index` vaut toujours la position dans le tableau. La securite ne
repose donc pas sur un `id` stable mais sur la verification `before`
litterale faite a l'application (voir `cv_proposal_service`) : si le contenu
a bouge entre la generation d'une proposition et son application, la
proposition est rejetee au lieu d'ecraser le mauvais element.

Ce module travaille sur le DOCUMENT MONGO BRUT (`dict`), pas sur le modele
`Cv` : c'est ce document que l'on relit, modifie et re-ecrit.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

# Valeur d'un champ adressable : texte, liste de puces, ou objet (design).
TargetValue = Any


class TargetError(Exception):
    """Chemin inconnu, hors bornes, ou type de valeur incompatible."""


_EXPERIENCE_RE = re.compile(r"^experience:(\d+)\.(description|missions|achievements)$")
_EDUCATION_RE = re.compile(r"^education:(\d+)\.description$")
_PROJECT_RE = re.compile(r"^project:(\d+)\.(description|achievements)$")
_CUSTOM_ENTRY_RE = re.compile(r"^custom_section:(\d+)\.entries\.(\d+)\.description$")

# Champs plats adressables : `target` -> cle du document CV.
_SCALAR_TARGETS = {
    "summary": "professional_summary",
    "objective": "professional_objective",
    "headline": "headline",
}

_LIST_FIELDS = ("missions", "achievements")


def _item(collection: List[Dict[str, Any]], index: int, label: str) -> Dict[str, Any]:
    if index < 0 or index >= len(collection):
        raise TargetError("{0} : index {1} hors bornes ({2} element(s)).".format(label, index, len(collection)))
    return collection[index]


def _locate(document: Dict[str, Any], target: str) -> Tuple[Dict[str, Any], str]:
    """Resout un `target` en (conteneur, cle) directement modifiable.

    `design_settings` est traite a part par les appelants (fusion partielle),
    il n'est pas resolu ici.
    """
    if target in _SCALAR_TARGETS:
        return document, _SCALAR_TARGETS[target]

    match = _EXPERIENCE_RE.match(target)
    if match:
        entry = _item(document.get("experiences") or [], int(match.group(1)), "experience")
        return entry, match.group(2)

    match = _EDUCATION_RE.match(target)
    if match:
        entry = _item(document.get("education_entries") or [], int(match.group(1)), "education")
        return entry, "description"

    match = _PROJECT_RE.match(target)
    if match:
        entry = _item(document.get("projects") or [], int(match.group(1)), "project")
        return entry, match.group(2)

    match = _CUSTOM_ENTRY_RE.match(target)
    if match:
        section = _item(document.get("custom_sections") or [], int(match.group(1)), "custom_section")
        entry = _item(section.get("entries") or [], int(match.group(2)), "custom_section.entries")
        return entry, "description"

    raise TargetError('Chemin inconnu : "{0}".'.format(target))


def is_supported(target: str) -> bool:
    return target == "design_settings" or any(
        (
            target in _SCALAR_TARGETS,
            _EXPERIENCE_RE.match(target) is not None,
            _EDUCATION_RE.match(target) is not None,
            _PROJECT_RE.match(target) is not None,
            _CUSTOM_ENTRY_RE.match(target) is not None,
        )
    )


def read_target(document: Dict[str, Any], target: str) -> TargetValue:
    """Lit la valeur actuelle d'un chemin. Leve `TargetError` si le chemin n'existe pas."""
    if target == "design_settings":
        return document.get("design_settings") or {}
    container, key = _locate(document, target)
    return container.get(key)


def write_target(document: Dict[str, Any], target: str, value: TargetValue) -> None:
    """Ecrit une valeur a un chemin, en place, apres controle de type.

    `design_settings` est FUSIONNE (seules les cles fournies changent) plutot
    que remplace : une proposition de design ne porte que les reglages
    qu'elle modifie.
    """
    if target == "design_settings":
        if not isinstance(value, dict):
            raise TargetError("design_settings attend un objet.")
        merged = dict(document.get("design_settings") or {})
        merged.update(value)
        document["design_settings"] = merged
        return

    container, key = _locate(document, target)

    if key in _LIST_FIELDS:
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise TargetError('"{0}" attend une liste de chaines.'.format(target))
        container[key] = list(value)
        return

    if not isinstance(value, str):
        raise TargetError('"{0}" attend une chaine.'.format(target))
    container[key] = value


def label_for(document: Dict[str, Any], target: str) -> Optional[str]:
    """Libelle lisible d'un chemin, pour l'affichage des propositions.

    Best effort : renvoie `None` si le chemin ne se resout pas (le libelle
    est un confort, il ne doit jamais faire echouer un traitement).
    """
    if target == "design_settings":
        return "Mise en forme"
    if target in _SCALAR_TARGETS:
        return {
            "summary": "Profil professionnel",
            "objective": "Objectif professionnel",
            "headline": "Titre professionnel",
        }[target]

    try:
        match = _EXPERIENCE_RE.match(target)
        if match:
            entry = _item(document.get("experiences") or [], int(match.group(1)), "experience")
            return "Expérience — {0} @ {1}".format(entry.get("job_title") or "?", entry.get("company") or "?")

        match = _EDUCATION_RE.match(target)
        if match:
            entry = _item(document.get("education_entries") or [], int(match.group(1)), "education")
            return "Formation — {0}, {1}".format(entry.get("degree") or "?", entry.get("institution") or "?")

        match = _PROJECT_RE.match(target)
        if match:
            entry = _item(document.get("projects") or [], int(match.group(1)), "project")
            return "Projet — {0}".format(entry.get("name") or "?")

        match = _CUSTOM_ENTRY_RE.match(target)
        if match:
            section = _item(document.get("custom_sections") or [], int(match.group(1)), "custom_section")
            entry = _item(section.get("entries") or [], int(match.group(2)), "entries")
            return "{0} — {1}".format(section.get("title") or "Section", entry.get("title") or "")
    except TargetError:
        return None
    return None


def supported_targets(document: Dict[str, Any]) -> List[str]:
    """Liste tous les chemins RENSEIGNES d'un CV donne (utilise par le diff de versions)."""
    targets: List[str] = ["design_settings"]
    for target, field in _SCALAR_TARGETS.items():
        if document.get(field):
            targets.append(target)

    for index, entry in enumerate(document.get("experiences") or []):
        for field in ("description", "missions", "achievements"):
            if entry.get(field):
                targets.append("experience:{0}.{1}".format(index, field))

    for index, entry in enumerate(document.get("education_entries") or []):
        if entry.get("description"):
            targets.append("education:{0}.description".format(index))

    for index, entry in enumerate(document.get("projects") or []):
        for field in ("description", "achievements"):
            if entry.get(field):
                targets.append("project:{0}.{1}".format(index, field))

    for section_index, section in enumerate(document.get("custom_sections") or []):
        for entry_index, entry in enumerate(section.get("entries") or []):
            if entry.get("description"):
                targets.append(
                    "custom_section:{0}.entries.{1}.description".format(section_index, entry_index)
                )

    return targets
