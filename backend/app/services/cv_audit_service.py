"""Audit du CV : detection des erreurs eliminatoires et score de qualite.

ENTIEREMENT DETERMINISTE, sans aucun appel IA. Deux raisons :

1. Un score qui varie sans que le CV ait bouge detruit la confiance du
   candidat. Le meme CV doit toujours donner le meme score.
2. L'audit doit rester disponible quand le fournisseur IA ne l'est pas -
   meme principe que `ats_service`, dont ce module reprend et etend
   l'approche.

Les corrections sures produites ici sortent au FORMAT DE PROPOSITION commun
(voir `cv_proposal_service`) : elles empruntent donc le meme chemin
d'ecriture, la meme validation et le meme historique que les ameliorations
IA. Aucun raccourci d'ecriture propre a l'audit.

Limite assumee : la categorie A du cahier des charges prevoit un vrai
correcteur orthographique (LanguageTool). La dependance n'est pas installee
(elle exige un runtime Java ou un service distant) : sont donc traitees ici
les seules anomalies typographiques detectables de facon fiable et sans
dictionnaire. Une faute d'orthographe reelle n'est PAS detectee - le dire
plutot que de laisser croire le contraire.
"""

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from app.models_mongo.cv import Cv
from app.services import cv_style_catalog

BLOCKING = "blocking"
IMPORTANT = "important"
MINOR = "minor"

SEVERITY_PENALTY = {BLOCKING: 15, IMPORTANT: 6, MINOR: 2}

CATEGORY_LABELS = {
    "A": "Typographie",
    "B": "Incohérences",
    "C": "Compatibilité ATS",
    "D": "Champs manquants",
    "E": "Mentions à risque",
}

COUNTRY_LABELS = {
    "FR": "France",
    "DE": "Allemagne",
    "TN": "Tunisie",
    "UK": "Royaume-Uni",
    "US": "États-Unis",
    "CA": "Canada",
    "INT": "International / anglophone",
}

# Regles dependantes du pays de candidature. `None` = aucune anomalie.
# "expected" = l'absence de l'element est signalee, pas sa presence.
_COUNTRY_RULES: Dict[str, Dict[str, Optional[str]]] = {
    "FR": {"photo": None, "birth_date": MINOR, "nationality": MINOR, "address": MINOR},
    "DE": {"photo": "expected", "birth_date": None, "nationality": None, "address": None},
    "TN": {"photo": None, "birth_date": None, "nationality": None, "address": MINOR},
    "UK": {"photo": BLOCKING, "birth_date": BLOCKING, "nationality": IMPORTANT, "address": IMPORTANT},
    "US": {"photo": BLOCKING, "birth_date": BLOCKING, "nationality": BLOCKING, "address": IMPORTANT},
    "CA": {"photo": BLOCKING, "birth_date": BLOCKING, "nationality": IMPORTANT, "address": IMPORTANT},
    "INT": {"photo": IMPORTANT, "birth_date": IMPORTANT, "nationality": MINOR, "address": MINOR},
}

_RISK_LABELS = {
    "photo": "Photo de profil",
    "birth_date": "Date de naissance",
    "nationality": "Nationalité",
    "address": "Adresse postale complète",
}

# Intitules de section attendus par les ATS. Un titre personnalise trop
# original ("Mon parcours") empeche le rapprochement automatique.
_STANDARD_SECTION_WORDS = (
    "experience",
    "experiences",
    "formation",
    "formations",
    "education",
    "competence",
    "competences",
    "skills",
    "langue",
    "langues",
    "certification",
    "certifications",
    "projet",
    "projets",
    "profil",
    "resume",
    "benevolat",
    "publication",
    "publications",
    "interet",
    "interets",
    "loisirs",
    "distinctions",
    "references",
)

_DOUBLE_SPACE_RE = re.compile(r"  +")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;])")
_STRAIGHT_APOSTROPHE_RE = re.compile(r"\w'\w")


def _strip_accents_lower(value: str) -> str:
    import unicodedata

    return "".join(
        char
        for char in unicodedata.normalize("NFD", value.lower())
        if unicodedata.category(char) != "Mn"
    )


def _issue(
    issue_id: str,
    category: str,
    severity: str,
    title: str,
    detail: str,
    fix_mode: str = "none",
    target: Optional[str] = None,
    fix: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "id": issue_id,
        "category": category,
        "category_label": CATEGORY_LABELS[category],
        "severity": severity,
        "title": title,
        "detail": detail,
        "target": target,
        "fix_mode": fix_mode,
        "fix": fix,
    }


# ---------------------------------------------------------------------------
# Categorie A - typographie (deterministe, sans dictionnaire)
# ---------------------------------------------------------------------------


def _text_targets(cv: Cv) -> List[Tuple[str, str]]:
    """Blocs textuels adressables, sous forme (target, texte)."""
    blocks: List[Tuple[str, str]] = []
    if cv.professional_summary:
        blocks.append(("summary", cv.professional_summary))
    if cv.professional_objective:
        blocks.append(("objective", cv.professional_objective))
    for exp in cv.experiences:
        if exp.description:
            blocks.append(("experience:{0}.description".format(exp.order_index), exp.description))
    for edu in cv.education_entries:
        if edu.description:
            blocks.append(("education:{0}.description".format(edu.order_index), edu.description))
    for project in cv.projects:
        if project.description:
            blocks.append(("project:{0}.description".format(project.order_index), project.description))
    return blocks


def _clean_typography(text: str) -> str:
    cleaned = _DOUBLE_SPACE_RE.sub(" ", text)
    cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", cleaned)
    return cleaned.strip()


def _audit_typography(cv: Cv) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []
    for target, text in _text_targets(cv):
        cleaned = _clean_typography(text)
        if cleaned != text:
            issues.append(
                _issue(
                    "typo:{0}".format(target),
                    "A",
                    MINOR,
                    "Espaces superflus",
                    "Espaces doubles ou espace avant une ponctuation.",
                    fix_mode="auto",
                    target=target,
                    fix={"before": text, "after": cleaned},
                )
            )
    return issues


# ---------------------------------------------------------------------------
# Categorie B - incoherences
# ---------------------------------------------------------------------------


def _period_months(start: Optional[date], end: Optional[date], is_current: bool) -> int:
    if start is None:
        return 0
    finish = end or (date.today() if is_current else None)
    if finish is None:
        return 0
    return max(0, (finish.year - start.year) * 12 + (finish.month - start.month))


def _audit_consistency(cv: Cv) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []
    today = date.today()

    for exp in cv.experiences:
        label = "{0} chez {1}".format(exp.job_title, exp.company)
        if exp.start_date and exp.end_date and exp.end_date < exp.start_date:
            issues.append(
                _issue(
                    "date-order:{0}".format(exp.order_index),
                    "B",
                    BLOCKING,
                    "Date de fin antérieure à la date de début",
                    "{0} : {1} → {2}.".format(label, exp.start_date, exp.end_date),
                )
            )
        for field, value in (("début", exp.start_date), ("fin", exp.end_date)):
            if value and value > today:
                issues.append(
                    _issue(
                        "date-future:{0}:{1}".format(exp.order_index, field),
                        "B",
                        BLOCKING,
                        "Date située dans le futur",
                        "{0} : date de {1} au {2}.".format(label, field, value),
                    )
                )

    current = [exp for exp in cv.experiences if exp.is_current]
    if len(current) > 1:
        issues.append(
            _issue(
                "multiple-current",
                "B",
                BLOCKING,
                "Plusieurs expériences marquées « poste actuel »",
                " et ".join("{0} ({1})".format(exp.company, exp.job_title) for exp in current),
                fix_mode="choice",
                fix={
                    "question": "Quel poste occupez-vous actuellement ?",
                    "options": [
                        {
                            "value": exp.order_index,
                            "label": "{0} — {1}".format(exp.job_title, exp.company),
                        }
                        for exp in current
                    ],
                },
            )
        )

    dated = sorted(
        [exp for exp in cv.experiences if exp.start_date],
        key=lambda exp: exp.start_date,
    )
    for previous, following in zip(dated, dated[1:]):
        previous_end = previous.end_date or (today if previous.is_current else None)
        if previous_end and following.start_date and following.start_date < previous_end:
            if not previous.is_current:
                issues.append(
                    _issue(
                        "overlap:{0}:{1}".format(previous.order_index, following.order_index),
                        "B",
                        IMPORTANT,
                        "Chevauchement entre deux expériences",
                        "{0} se termine le {1}, {2} commence le {3}.".format(
                            previous.company, previous_end, following.company, following.start_date
                        ),
                    )
                )
        if previous_end and following.start_date:
            gap = (following.start_date.year - previous_end.year) * 12 + (
                following.start_date.month - previous_end.month
            )
            if gap > 6:
                issues.append(
                    _issue(
                        "gap:{0}:{1}".format(previous.order_index, following.order_index),
                        "B",
                        IMPORTANT,
                        "Interruption de plus de 6 mois",
                        "{0} mois entre {1} et {2}. Une ligne d'explication évite la question en entretien.".format(
                            gap, previous.company, following.company
                        ),
                    )
                )

    if cv.years_experience is not None and cv.experiences:
        total_months = sum(
            _period_months(exp.start_date, exp.end_date, exp.is_current) for exp in cv.experiences
        )
        if total_months > 0:
            computed = round(total_months / 12)
            if abs(computed - cv.years_experience) >= 2:
                issues.append(
                    _issue(
                        "years-mismatch",
                        "B",
                        IMPORTANT,
                        "Années d'expérience incohérentes avec les dates",
                        "Vous annoncez {0} an(s), vos périodes en totalisent environ {1}.".format(
                            cv.years_experience, computed
                        ),
                    )
                )

    # Non implemente : "competence citee dans le resume mais absente de la
    # section Competences" (categorie B, gravite mineure du cahier des
    # charges). Distinguer une techno d'un nom propre ou d'un mot capitalise
    # en debut de phrase demande un lexique metier ; sans lui, la regle
    # produit surtout des faux positifs - plus nuisibles qu'utiles sur un
    # ecran dont toute la valeur tient a la fiabilite de ce qu'il signale.

    return issues


# ---------------------------------------------------------------------------
# Categorie C - compatibilite ATS
# ---------------------------------------------------------------------------


def _ats_level(collection: List[Dict[str, Any]], key: Optional[str], match_field: str = "key") -> Optional[str]:
    if key is None:
        return None
    for entry in collection:
        if entry[match_field] == key:
            return entry["ats"]
    return None


def _audit_ats(cv: Cv) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []
    from app.services.ats_service import has_action_verbs
    if cv.experiences and not has_action_verbs(cv):
        issues.append(_issue(
            'ats-action-verbs', 'C', MINOR, 'Valorisez vos actions',
            'Commencez vos missions par des verbes d’action (Conçu, Développé, Piloté). '
            'Ajoutez uniquement des résultats chiffrés que vous pouvez justifier.',
        ))
    design = cv.design_settings or {}
    layout = design.get("layout")

    if layout in ("two_column", "sidebar"):
        label = next((item["label"] for item in cv_style_catalog.LAYOUTS if item["key"] == layout), layout)
        issues.append(
            _issue(
                "ats-layout",
                "C",
                IMPORTANT,
                "Mise en page à plusieurs colonnes",
                "{0} : {1}".format(label, cv_style_catalog.ATS_LAYOUT_WARNING),
                fix_mode="redirect",
                fix={"panel": "design", "setting": "layout", "value": "single"},
            )
        )

    if design.get("show_skill_bars"):
        issues.append(
            _issue(
                "ats-skill-bars",
                "C",
                IMPORTANT,
                "Barres de niveau de compétence",
                "Non interprétables par les ATS et jugées imprécises par les recruteurs.",
                fix_mode="redirect",
                fix={"panel": "design", "setting": "show_skill_bars", "value": False},
            )
        )

    if design.get("show_contact_icons") and not design.get("show_section_dividers"):
        issues.append(
            _issue(
                "ats-contact-icons",
                "C",
                MINOR,
                "Coordonnées signalées par des icônes seules",
                "Une icône n'est pas lue par un ATS : conservez un libellé texte à côté.",
            )
        )

    if design.get("show_watermark"):
        issues.append(
            _issue(
                "ats-watermark",
                "C",
                MINOR,
                "Filigrane en arrière-plan",
                "Peut gêner la lecture automatique du texte situé dessus.",
                fix_mode="redirect",
                fix={"panel": "design", "setting": "show_watermark", "value": False},
            )
        )

    font_level = _ats_level(cv_style_catalog.FONT_PAIRS, design.get("font_pair_key"))
    if font_level == "risk":
        issues.append(
            _issue(
                "ats-font",
                "C",
                MINOR,
                "Police peu standard",
                "Cette police peut ne pas être disponible côté recruteur ; prévoyez un export PDF.",
                fix_mode="redirect",
                fix={"panel": "design", "setting": "font_pair_key", "value": "arial"},
            )
        )

    for section in cv.custom_sections:
        normalized = _strip_accents_lower(section.title or "")
        if normalized and not any(word in normalized for word in _STANDARD_SECTION_WORDS):
            issues.append(
                _issue(
                    "ats-section-title:{0}".format(section.order_index),
                    "C",
                    IMPORTANT,
                    "Titre de section non standard",
                    "« {0} » risque de ne pas être rattaché à une rubrique connue par un ATS.".format(
                        section.title
                    ),
                )
            )

    return issues


# ---------------------------------------------------------------------------
# Categorie D - champs manquants
# ---------------------------------------------------------------------------


def _audit_missing(cv: Cv) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []
    required = [
        ("email", cv.email, BLOCKING, "Adresse email"),
        ("phone", cv.phone, BLOCKING, "Numéro de téléphone"),
        ("headline", cv.headline, IMPORTANT, "Titre professionnel"),
        ("city", cv.city, MINOR, "Ville"),
    ]
    for key, value, severity, label in required:
        if not value:
            issues.append(
                _issue(
                    "missing:{0}".format(key),
                    "D",
                    severity,
                    "{0} absent".format(label),
                    "Un recruteur doit pouvoir vous identifier et vous joindre sans chercher.",
                )
            )

    for exp in cv.experiences:
        if not exp.start_date:
            issues.append(
                _issue(
                    "missing-date:{0}".format(exp.order_index),
                    "D",
                    IMPORTANT,
                    "Expérience sans date",
                    "{0} chez {1} : aucune période renseignée.".format(exp.job_title, exp.company),
                )
            )

    if not cv.professional_summary:
        issues.append(
            _issue(
                "missing:summary",
                "D",
                IMPORTANT,
                "Profil professionnel absent",
                "C'est le premier bloc lu par un recruteur.",
            )
        )

    return issues


# ---------------------------------------------------------------------------
# Categorie E - mentions a risque selon le pays
# ---------------------------------------------------------------------------


def _audit_risky_mentions(cv: Cv, country: str) -> List[Dict[str, Any]]:
    rules = _COUNTRY_RULES.get(country, _COUNTRY_RULES["FR"])
    country_label = COUNTRY_LABELS.get(country, country)
    present = {
        "photo": bool(cv.photo_url),
        "birth_date": bool(cv.birth_date or cv.age),
        "nationality": bool(cv.nationality),
        "address": bool(cv.address),
    }

    issues: List[Dict[str, Any]] = []
    for key, rule in rules.items():
        label = _RISK_LABELS[key]
        if rule == "expected":
            if not present[key]:
                issues.append(
                    _issue(
                        "risk:{0}".format(key),
                        "E",
                        MINOR,
                        "{0} absente".format(label),
                        "En {0}, son absence est remarquée.".format(country_label),
                    )
                )
            continue
        if rule is None or not present[key]:
            continue
        issues.append(
            _issue(
                "risk:{0}".format(key),
                "E",
                rule,
                "{0} présente".format(label),
                "Pour une candidature en {0}, cette information est à retirer : elle expose au rejet pour "
                "motif de discrimination.".format(country_label),
                fix_mode="redirect",
                fix={"panel": "profile", "field": key},
            )
        )

    return issues


# ---------------------------------------------------------------------------
# Score et rapport
# ---------------------------------------------------------------------------


def compute_score(issues: List[Dict[str, Any]]) -> int:
    """Score 0-100 par penalites. Strictement deterministe : meme CV, meme score."""
    penalty = sum(SEVERITY_PENALTY[issue["severity"]] for issue in issues)
    return max(0, min(100, 100 - penalty))


def audit(cv: Cv, country: Optional[str] = None) -> Dict[str, Any]:
    """Rapport complet : anomalies classees par gravite et score associe."""
    effective_country = country or getattr(cv, "country_profile", None) or "FR"

    issues: List[Dict[str, Any]] = []
    issues.extend(_audit_typography(cv))
    issues.extend(_audit_consistency(cv))
    issues.extend(_audit_ats(cv))
    issues.extend(_audit_missing(cv))
    issues.extend(_audit_risky_mentions(cv, effective_country))

    order = {BLOCKING: 0, IMPORTANT: 1, MINOR: 2}
    issues.sort(key=lambda item: (order[item["severity"]], item["category"], item["id"]))

    counts = {
        BLOCKING: sum(1 for item in issues if item["severity"] == BLOCKING),
        IMPORTANT: sum(1 for item in issues if item["severity"] == IMPORTANT),
        MINOR: sum(1 for item in issues if item["severity"] == MINOR),
    }

    return {
        "score": compute_score(issues),
        "country": effective_country,
        "country_label": COUNTRY_LABELS.get(effective_country, effective_country),
        "counts": counts,
        "issues": issues,
        "spellcheck_available": False,
    }


def auto_fix_proposals(cv: Cv, issue_ids: List[str], country: Optional[str] = None) -> List[Dict[str, Any]]:
    """Convertit les anomalies auto-corrigeables en propositions standard.

    Le format est celui de `cv_proposal_service` : les corrections d'audit
    passent donc par le meme validateur et le meme historique que le reste.
    """
    selected = set(issue_ids)
    report = audit(cv, country)

    proposals: List[Dict[str, Any]] = []
    for issue in report["issues"]:
        if issue["id"] not in selected or issue["fix_mode"] != "auto" or not issue.get("fix"):
            continue
        proposals.append(
            {
                "id": issue["id"],
                "target": issue["target"],
                "section_label": issue["title"],
                "option_key": "audit:{0}".format(issue["category"]),
                "before": issue["fix"]["before"],
                "after": issue["fix"]["after"],
                "reason": issue["detail"],
                "auto_applicable": True,
            }
        )
    return proposals
