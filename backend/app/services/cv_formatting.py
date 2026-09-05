"""Passe deterministe du bouton Forme : coherence typographique.

Environ la moitie des options de l'axe Forme se traitent en code plutot
qu'avec un modele : c'est plus rapide, gratuit et surtout REPRODUCTIBLE. Une
uniformisation de format de date ne doit pas dependre de l'humeur d'un
modele.

Chaque regle produit des propositions au format commun
(`cv_proposal_service`), marquees `auto_applicable: True` : le frontend les
pre-coche et les regroupe sous une seule case "corrections de coherence".

Les regles ne touchent qu'a la FORME. Aucune ne reecrit le fond, aucune ne
supprime d'information - c'est ce qui permet de les appliquer sans relecture
mot a mot.
"""

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.models_mongo.cv import Cv

# --- Regles individuelles ---------------------------------------------------

_DOUBLE_SPACE_RE = re.compile(r"  +")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"[  ]+([,.;:!?])")
_MULTI_PUNCT_RE = re.compile(r"([,.;:])\1+")

# Nombre suivi d'une unite, avec ou sans espace : "15%", "3ans", "2M€".
_NUMBER_UNIT_RE = re.compile(r"(\d)\s*(%|€|\$|k€|k\$|M€|ans?|mois|h)\b", re.IGNORECASE)

_STRAIGHT_QUOTE_RE = re.compile(r"(\w)'(\w)")
_DOUBLE_QUOTE_RE = re.compile(r'"([^"]+)"')

_DATE_SLASH_RE = re.compile(r"\b(\d{1,2})/(\d{4})\b")
_DATE_DOT_RE = re.compile(r"\b(\d{1,2})\.(\d{4})\b")
_DATE_DASH_RE = re.compile(r"\b(\d{1,2})-(\d{4})\b")


def _fix_spacing(text: str) -> str:
    result = _DOUBLE_SPACE_RE.sub(" ", text)
    result = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", result)
    result = _MULTI_PUNCT_RE.sub(r"\1", result)
    return result.strip()


def _fix_number_units(text: str) -> str:
    """Espace insecable fine entre nombre et unite, convention typographique francaise."""
    return _NUMBER_UNIT_RE.sub(lambda m: "{0} {1}".format(m.group(1), m.group(2)), text)


def _fix_quotes(text: str) -> str:
    result = _STRAIGHT_QUOTE_RE.sub(lambda m: "{0}’{1}".format(m.group(1), m.group(2)), text)
    result = _DOUBLE_QUOTE_RE.sub(lambda m: "« {0} »".format(m.group(1).strip()), result)
    return result


def _fix_date_format(text: str) -> str:
    """Uniformise les dates ecrites en toutes lettres vers MM/AAAA."""
    result = _DATE_DOT_RE.sub(lambda m: "{0}/{1}".format(m.group(1).zfill(2), m.group(2)), text)
    result = _DATE_DASH_RE.sub(lambda m: "{0}/{1}".format(m.group(1).zfill(2), m.group(2)), result)
    result = _DATE_SLASH_RE.sub(lambda m: "{0}/{1}".format(m.group(1).zfill(2), m.group(2)), result)
    return result


# Chaque entree : cle d'option -> (libelle, transformation, s'applique aux puces)
_TEXT_RULES: Dict[str, Tuple[str, Callable[[str], str]]] = {
    "spacing": ("Espaces doubles et espaces avant ponctuation", _fix_spacing),
    "number_units": ("Écriture des nombres et unités", _fix_number_units),
    "quotes": ("Guillemets et apostrophes typographiques", _fix_quotes),
    "date_format": ("Format des dates (MM/AAAA)", _fix_date_format),
}


def _apply_rules(text: str, options: List[str]) -> str:
    result = text
    for key in options:
        rule = _TEXT_RULES.get(key)
        if rule:
            result = rule[1](result)
    return result


# --- Regles portant sur une liste de puces -----------------------------------


def _harmonize_bullet_punctuation(bullets: List[str]) -> Optional[List[str]]:
    """Aligne la ponctuation finale des puces sur la forme majoritaire."""
    meaningful = [bullet.strip() for bullet in bullets if bullet.strip()]
    if len(meaningful) < 2:
        return None

    with_period = sum(1 for bullet in meaningful if bullet.endswith("."))
    if with_period == 0 or with_period == len(meaningful):
        return None

    target_has_period = with_period * 2 >= len(meaningful)
    harmonized = []
    for bullet in bullets:
        stripped = bullet.strip()
        if not stripped:
            harmonized.append(bullet)
            continue
        if target_has_period and not stripped.endswith("."):
            harmonized.append(stripped + ".")
        elif not target_has_period and stripped.endswith("."):
            harmonized.append(stripped.rstrip("."))
        else:
            harmonized.append(stripped)
    return harmonized if harmonized != bullets else None


def _capitalize_bullets(bullets: List[str]) -> Optional[List[str]]:
    changed = [
        bullet[0].upper() + bullet[1:] if bullet and bullet[0].islower() else bullet for bullet in bullets
    ]
    return changed if changed != bullets else None


_BULLET_RULES: Dict[str, Tuple[str, Callable[[List[str]], Optional[List[str]]]]] = {
    "bullet_punctuation": ("Ponctuation de fin de puce", _harmonize_bullet_punctuation),
    "capitalization": ("Majuscules en début de puce", _capitalize_bullets),
}

# Options traitees ici, sans appel au modele.
DETERMINISTIC_OPTIONS = tuple(_TEXT_RULES) + tuple(_BULLET_RULES)


def _blocks(cv: Cv) -> List[Tuple[str, str, str]]:
    """(target, libelle de section, texte) de tous les blocs de prose."""
    blocks: List[Tuple[str, str, str]] = []
    if cv.professional_summary:
        blocks.append(("summary", "Profil professionnel", cv.professional_summary))
    if cv.professional_objective:
        blocks.append(("objective", "Objectif professionnel", cv.professional_objective))
    for exp in cv.experiences:
        label = "Expérience — {0} @ {1}".format(exp.job_title, exp.company)
        if exp.description:
            blocks.append(("experience:{0}.description".format(exp.order_index), label, exp.description))
    for edu in cv.education_entries:
        if edu.description:
            blocks.append(
                (
                    "education:{0}.description".format(edu.order_index),
                    "Formation — {0}".format(edu.degree),
                    edu.description,
                )
            )
    for project in cv.projects:
        if project.description:
            blocks.append(
                (
                    "project:{0}.description".format(project.order_index),
                    "Projet — {0}".format(project.name),
                    project.description,
                )
            )
    return blocks


def _bullet_lists(cv: Cv) -> List[Tuple[str, str, List[str]]]:
    lists: List[Tuple[str, str, List[str]]] = []
    for exp in cv.experiences:
        label = "Expérience — {0} @ {1}".format(exp.job_title, exp.company)
        for field in ("missions", "achievements"):
            values = getattr(exp, field) or []
            if values:
                lists.append(("experience:{0}.{1}".format(exp.order_index, field), label, list(values)))
    for project in cv.projects:
        if project.achievements:
            lists.append(
                (
                    "project:{0}.achievements".format(project.order_index),
                    "Projet — {0}".format(project.name),
                    list(project.achievements),
                )
            )
    return lists


def build_proposals(cv: Cv, options: List[str]) -> List[Dict[str, Any]]:
    """Applique les regles deterministes demandees et retourne les propositions."""
    text_options = [key for key in options if key in _TEXT_RULES]
    bullet_options = [key for key in options if key in _BULLET_RULES]

    proposals: List[Dict[str, Any]] = []
    counter = 0

    for target, section_label, text in _blocks(cv):
        rewritten = _apply_rules(text, text_options)
        if rewritten != text:
            counter += 1
            proposals.append(
                {
                    "id": "fmt_{0}".format(counter),
                    "target": target,
                    "section_label": section_label,
                    "option_key": "formatting",
                    "before": text,
                    "after": rewritten,
                    "reason": "Cohérence typographique.",
                    "auto_applicable": True,
                }
            )

    for target, section_label, bullets in _bullet_lists(cv):
        rewritten = [_apply_rules(bullet, text_options) for bullet in bullets]
        for key in bullet_options:
            applied = _BULLET_RULES[key][1](rewritten)
            if applied is not None:
                rewritten = applied
        if rewritten != bullets:
            counter += 1
            proposals.append(
                {
                    "id": "fmt_{0}".format(counter),
                    "target": target,
                    "section_label": section_label,
                    "option_key": "formatting",
                    "before": bullets,
                    "after": rewritten,
                    "reason": "Cohérence typographique.",
                    "auto_applicable": True,
                }
            )

    return proposals
