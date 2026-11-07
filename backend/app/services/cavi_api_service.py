"""Logique des routes reprises du backend Cavi, branchee sur les services TunWork.

- Les appels IA passent par la chaine Gemini commune (`services/ai/service.py`) :
  pool de cles, replis, budget, suivi des tokens. Plus d'appel HTTP direct ni de
  cle codee en dur comme dans `cavi/backend/app/services/gemini_service.py`.
- Le moteur heuristique de secours de Cavi, qui inventait identite,
  employeurs et resultats, n'est pas repris : un echec IA leve
  `AIServiceUnavailableError` (503 cote route).
- L'evaluation ATS reprend le bareme de Cavi, avec la liste de verbes d'action
  partagee par l'audit natif (`ats_service.ACTION_VERBS`).
"""
import json
import re
import time
from typing import Any, Dict, List

from pydantic import ValidationError

from app.schemas.cavi_api import AtsScoreResponse, PromptRequest, ResumeData, SuggestionItem
from app.services.ai import prompts, service as ai
from app.services.ats_service import ACTION_VERBS

GENERATE_MAX_TOKENS = 8192

_LANGUAGE_NAMES = {'fr': 'français', 'en': 'anglais'}


def _as_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        return [value]
    return []


def _text(value: Any) -> str:
    return str(value).strip() if value not in (None, "") else ""


def _normalize_resume_dict(parsed: Any) -> Dict[str, Any]:
    """Normalisation de Cavi (listes, chaines isolees, ids), sans valeur fabriquee."""
    parsed = parsed if isinstance(parsed, dict) else {}
    parsed["personalInfo"] = parsed.get("personalInfo") if isinstance(parsed.get("personalInfo"), dict) else {}

    experiences = []
    for index, item in enumerate(_as_list(parsed.get("experiences"))):
        if isinstance(item, dict):
            item["id"] = item.get("id") or "exp-{0}".format(index + 1)
            item["bullets"] = [_text(b) for b in _as_list(item.get("bullets")) if _text(b)]
            experiences.append(item)
    parsed["experiences"] = experiences

    education = []
    for index, item in enumerate(_as_list(parsed.get("education"))):
        if isinstance(item, dict):
            item["id"] = item.get("id") or "edu-{0}".format(index + 1)
            item["highlights"] = [_text(h) for h in _as_list(item.get("highlights")) if _text(h)]
            education.append(item)
    parsed["education"] = education

    categories = []
    for c_index, category in enumerate(_as_list(parsed.get("skillCategories"))):
        if not isinstance(category, dict):
            continue
        skills = []
        for s_index, skill in enumerate(_as_list(category.get("skills"))):
            skill_id = "sk-{0}-{1}".format(c_index + 1, s_index + 1)
            if isinstance(skill, str) and skill.strip():
                skills.append({"id": skill_id, "name": skill.strip(), "level": ""})
            elif isinstance(skill, dict) and _text(skill.get("name")):
                skills.append({"id": skill.get("id") or skill_id, "name": _text(skill["name"]),
                               "level": _text(skill.get("level"))})
        categories.append({"id": category.get("id") or "cat-{0}".format(c_index + 1),
                           "categoryName": _text(category.get("categoryName")), "skills": skills})
    parsed["skillCategories"] = categories

    languages = []
    for index, item in enumerate(_as_list(parsed.get("languages"))):
        language_id = "lg-{0}".format(index + 1)
        if isinstance(item, str) and item.strip():
            languages.append({"id": language_id, "language": item.strip(), "proficiency": ""})
        elif isinstance(item, dict) and _text(item.get("language")):
            languages.append({"id": item.get("id") or language_id, "language": _text(item["language"]),
                              "proficiency": _text(item.get("proficiency"))})
    parsed["languages"] = languages

    certifications = []
    for index, item in enumerate(_as_list(parsed.get("certifications"))):
        cert_id = "cert-{0}".format(index + 1)
        if isinstance(item, str) and item.strip():
            certifications.append({"id": cert_id, "name": item.strip(), "issuer": "", "date": ""})
        elif isinstance(item, dict) and _text(item.get("name")):
            certifications.append({"id": item.get("id") or cert_id, "name": _text(item["name"]),
                                   "issuer": _text(item.get("issuer")), "date": _text(item.get("date"))})
    parsed["certifications"] = certifications

    projects = []
    for index, item in enumerate(_as_list(parsed.get("projects"))):
        if isinstance(item, dict) and (_text(item.get("title")) or _text(item.get("description"))):
            projects.append({"id": item.get("id") or "proj-{0}".format(index + 1),
                             "title": _text(item.get("title")), "role": _text(item.get("role")),
                             "description": _text(item.get("description")),
                             "technologies": [_text(t) for t in _as_list(item.get("technologies")) if _text(t)],
                             "link": _text(item.get("link")), "github": _text(item.get("github"))})
    parsed["projects"] = projects

    interests = []
    for index, item in enumerate(_as_list(parsed.get("interests"))):
        interest_id = "int-{0}".format(index + 1)
        if isinstance(item, str) and item.strip():
            interests.append({"id": interest_id, "name": item.strip(), "details": ""})
        elif isinstance(item, dict) and _text(item.get("name")):
            interests.append({"id": item.get("id") or interest_id, "name": _text(item["name"]),
                              "details": _text(item.get("details"))})
    parsed["interests"] = interests
    return parsed


def generate_resume(request: PromptRequest) -> ResumeData:
    """POST /resume/generate de Cavi : notes libres -> ResumeData, sans persistance."""
    user_content = "Prompt du profil :\n{0}\n\nTon : {1}\nOptimisation 1-page : {2}\nLangue de rédaction : {3}".format(
        request.prompt, request.tone, request.onePageFit, _LANGUAGE_NAMES[request.language])
    if request.targetRole:
        user_content += "\nPoste visé : {0}".format(request.targetRole)
    normalized = _normalize_resume_dict(ai.complete_json(
        prompts.cavi_generate_system_prompt(), user_content, max_tokens=GENERATE_MAX_TOKENS, temperature=0.2))
    personal = normalized["personalInfo"]
    if not any(_text(personal.get(key)) for key in ("fullName", "jobTitle", "summary")) and not any(
            normalized[key] for key in ("experiences", "education", "skillCategories")):
        raise ai.AIServiceUnavailableError("Réponse vide.")
    normalized["id"] = "cv-{0}".format(int(time.time() * 1000))
    normalized["lastModified"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if not _text(normalized.get("title")):
        normalized["title"] = "CV {0}".format(_text(personal.get("jobTitle")) or "Professionnel").strip()
    try:
        return ResumeData.model_validate(normalized)
    except ValidationError as exc:
        raise ai.AIServiceUnavailableError("Réponse IA incompatible avec le format Cavi.") from exc


def improve_text(text: str, content_type: str = "bullet", tone: str = "impactful") -> str:
    """POST /resume/improve-text de Cavi."""
    raw = ai.complete_text(
        prompts.cavi_improve_text_system_prompt(content_type, tone), "Texte original :\n{0}".format(text)).strip()
    if raw.startswith("{") and raw.endswith("}"):
        # Certains modeles enveloppent la reponse dans un objet JSON (cas gere par Cavi).
        try:
            data = json.loads(raw)
            for key in ("improved_text", "improved", "text"):
                if isinstance(data.get(key), str) and data[key].strip():
                    return data[key].strip()
        except ValueError:
            pass
    improved = raw.strip("\"'").strip()
    if not improved:
        raise ai.AIServiceUnavailableError("Réponse vide.")
    return improved


_METRIC_RE = re.compile(r"\d+%|\d+\s*(k|€|\$|k€|utilisateurs|personnes|projets|requêtes|ms)", re.IGNORECASE)


def _word_count(resume: ResumeData) -> int:
    """Mots du contenu redige (Cavi comptait aussi les cles et ids du JSON)."""
    words = 0

    def visit(value: Any, key: str = "") -> None:
        nonlocal words
        if key in ("id", "lastModified", "theme", "photoUrl"):
            return
        if isinstance(value, str):
            words += len(value.split())
        elif isinstance(value, dict):
            for child_key, child in value.items():
                visit(child, child_key)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(resume.model_dump())
    return words


def evaluate_ats(resume: ResumeData) -> AtsScoreResponse:
    """POST /ats/evaluate de Cavi : bareme deterministe, sans appel IA."""
    suggestions: List[SuggestionItem] = []
    p = resume.personalInfo

    contact_score = 0
    if len(p.fullName.strip()) > 2:
        contact_score += 5
    if len(p.jobTitle.strip()) > 2:
        contact_score += 5
    if "@" in p.email:
        contact_score += 5
    if len(p.phone.strip()) > 5:
        contact_score += 5
    if len(p.location.strip()) > 2:
        contact_score += 3
    if p.linkedin or p.website or p.github:
        contact_score += 2
    if not p.jobTitle.strip():
        suggestions.append(SuggestionItem(
            type='warning', message='Ajoutez un intitulé de poste précis pour faciliter le ciblage des algorithmes ATS.'))

    summary_length = len(p.summary.strip())
    if summary_length > 60:
        summary_score = 15
    elif summary_length > 20:
        summary_score = 10
        suggestions.append(SuggestionItem(
            type='tip', message='Développez légèrement votre accroche professionnelle pour valoriser votre valeur ajoutée.'))
    else:
        summary_score = 0
        suggestions.append(SuggestionItem(
            type='warning',
            message='Un résumé professionnel en haut de page améliore considérablement le taux de lecture par les recruteurs.'))

    exp_score = action_verbs_count = metrics_count = 0
    if resume.experiences:
        exp_score += 10
        for experience in resume.experiences:
            for bullet in experience.bullets:
                if ACTION_VERBS.search(bullet):
                    action_verbs_count += 1
                if _METRIC_RE.search(bullet):
                    metrics_count += 1
        if action_verbs_count >= 3:
            exp_score += 10
        else:
            exp_score += 5
            suggestions.append(SuggestionItem(
                type='tip', message="Privilégiez les verbes d'action en début de puce (ex: Développé, Optimisé, Coordonné)."))
        if metrics_count >= 2:
            exp_score += 10
        else:
            exp_score += 5
            suggestions.append(SuggestionItem(
                type='tip', message='Ajoutez des métriques et indicateurs de performance chiffrés (ex: +30%, équipe de 5).'))
    else:
        suggestions.append(SuggestionItem(
            type='warning', message='Renseignez au moins une expérience ou projet professionnel marquant.'))

    total_skills = sum(len(category.skills) for category in resume.skillCategories)
    if total_skills >= 6:
        skills_score = 15
    elif total_skills >= 3:
        skills_score = 10
        suggestions.append(SuggestionItem(
            type='tip', message='Ajoutez entre 6 et 12 compétences techniques ciblées pour correspondre aux offres.'))
    else:
        skills_score = 0
        suggestions.append(SuggestionItem(
            type='warning', message='La liste des compétences est indispensable au référencement de votre CV.'))

    words = _word_count(resume)
    word_score = 15
    if words > 800:
        word_score = 8
        suggestions.append(SuggestionItem(
            type='warning', message='Le contenu est volumineux pour tenir sur 1 page A4. Pensez à condenser les phrases.'))
    elif words < 120:
        word_score = 8
        suggestions.append(SuggestionItem(
            type='tip', message='Votre CV est un peu court. Complétez avec vos formations et projets.'))

    if not suggestions:
        suggestions.append(SuggestionItem(
            type='success', message='Parfait ! Votre CV est équilibré, riche en mots-clés et hautement attractif.'))

    return AtsScoreResponse(
        overallScore=min(100, contact_score + summary_score + exp_score + skills_score + word_score),
        wordCountScore=word_score,
        actionVerbsScore=min(10, action_verbs_count * 3),
        sectionsCompletenessScore=contact_score + skills_score,
        quantifiedResultsScore=min(10, metrics_count * 5),
        formattingScore=15,
        suggestions=suggestions,
    )
