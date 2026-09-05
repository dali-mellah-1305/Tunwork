"""Compose les 8 sous-scores du diagnostic (Bouton 3 - "Analyser mon CV") a
partir des rapports deterministes deja produits par `cv_audit_service` et
`ats_service`.

Couche additive et SANS APPEL IA : ne recalcule rien, ne modifie ni l'un ni
l'autre module, qui restent testables independamment (voir le principe
"un score qui bouge sans que le CV bouge detruit la confiance" documente dans
`cv_audit_service`). Un sous-score qui ne peut pas etre calcule sans offre
d'emploi renvoie `value=None` plutot qu'un chiffre invente.
"""

from typing import Any, Dict, List, Optional

from app.models_mongo.cv import Cv

SEVERITY_PENALTY = {"blocking": 15, "important": 6, "minor": 2}

NO_JOB_DESCRIPTION_REASON = "Non évalué — ajoutez une offre d'emploi pour l'activer."


def _category_score(issues: List[Dict[str, Any]], categories: set) -> int:
    penalty = sum(
        SEVERITY_PENALTY[issue["severity"]] for issue in issues if issue["category"] in categories
    )
    return max(0, min(100, 100 - penalty))


def _sub_score(value: Optional[int], label: str, unavailable_reason: Optional[str] = None) -> Dict[str, Any]:
    return {"value": value, "label": label, "unavailable_reason": unavailable_reason}


def _keyword_ratio(ats_report: Optional[Dict[str, Any]]) -> Optional[float]:
    if not ats_report:
        return None
    matched = ats_report.get("matched_keywords") or []
    missing = ats_report.get("missing_keywords") or []
    total = len(matched) + len(missing)
    if total == 0:
        return None
    return len(matched) / total


def _headline_summary_text(cv: Cv) -> str:
    return " ".join(part for part in (cv.headline, cv.professional_summary) if part).lower()


def _clarity_score(cv: Cv) -> Dict[str, Any]:
    summary = cv.professional_summary or ""
    sentences = [s for s in _split_sentences(summary) if s.strip()]
    if not sentences:
        return _sub_score(None, "Clarté", "Non évalué — ajoutez un résumé professionnel pour l'activer.")
    avg_words = sum(len(s.split()) for s in sentences) / len(sentences)
    if avg_words <= 20:
        value = 100
    elif avg_words <= 30:
        value = 80
    else:
        value = 55
    return _sub_score(value, "Clarté")


def _split_sentences(text: str) -> List[str]:
    import re

    return re.split(r"[.!?\n]+", text)


def _skills_score(cv: Cv) -> Dict[str, Any]:
    count = len(cv.skills)
    if count >= 6:
        value = 100
    elif count >= 3:
        value = 80
    elif count >= 1:
        value = 50
    else:
        value = 20
    return _sub_score(value, "Compétences")


def _impact_score(cv: Cv, ats_report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not cv.experiences:
        return _sub_score(None, "Impact professionnel", "Non évalué — ajoutez une expérience pour l'activer.")
    has_quantified = bool(ats_report and ats_report.get("has_quantified_results"))
    return _sub_score(100 if has_quantified else 60, "Impact professionnel")


def _structure_score(issues: List[Dict[str, Any]]) -> Dict[str, Any]:
    return _sub_score(_category_score(issues, {"D"}), "Structure")


def _redaction_score(issues: List[Dict[str, Any]]) -> Dict[str, Any]:
    return _sub_score(_category_score(issues, {"A", "B"}), "Qualité rédactionnelle")


def _ats_score(issues: List[Dict[str, Any]], ats_report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    base = _category_score(issues, {"C"})
    ratio = _keyword_ratio(ats_report)
    if ratio is None:
        return _sub_score(base, "Compatibilité ATS")
    return _sub_score(round(base * 0.5 + 100 * ratio * 0.5), "Compatibilité ATS")


def _relevance_score(ats_report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    ratio = _keyword_ratio(ats_report)
    if ratio is None:
        return _sub_score(None, "Pertinence", NO_JOB_DESCRIPTION_REASON)
    return _sub_score(round(ratio * 100), "Pertinence")


def _personalization_score(cv: Cv, ats_report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not ats_report:
        return _sub_score(None, "Personnalisation", NO_JOB_DESCRIPTION_REASON)
    matched = ats_report.get("matched_keywords") or []
    if not matched:
        return _sub_score(None, "Personnalisation", NO_JOB_DESCRIPTION_REASON)
    pitch = _headline_summary_text(cv)
    in_pitch = sum(1 for keyword in matched if keyword in pitch)
    return _sub_score(round(100 * in_pitch / len(matched)), "Personnalisation")


def build_scorecard(
    cv: Cv,
    audit_report: Dict[str, Any],
    ats_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Calcule les 8 sous-scores affiches par le Bouton 3.

    `ats_report` est le resultat de `ats_service.analyze(cv, job_description)` ;
    passer `None` (ou un rapport sans offre) laisse "Pertinence" et
    "Personnalisation" a `None` plutot que d'inventer une valeur.
    """
    issues = audit_report["issues"]
    return {
        "structure": _structure_score(issues),
        "ats": _ats_score(issues, ats_report),
        "redaction": _redaction_score(issues),
        "impact": _impact_score(cv, ats_report),
        "skills": _skills_score(cv),
        "clarity": _clarity_score(cv),
        "relevance": _relevance_score(ats_report),
        "personalization": _personalization_score(cv, ats_report),
    }
