"""Orchestration des appels IA : construit les prompts, appelle le
fournisseur configure, et degrade proprement (jamais de fonctionnalite
simulee) si le service n'est pas configure ou ne repond pas.
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from openai import APIConnectionError, APIStatusError

from app.core.config import settings
from app.models.cv import Cv
from app.services.ai import prompts
from app.services.ai.client import get_client

logger = logging.getLogger("tunwork.ai")

MAX_EXPERIENCES_PER_GENERATE = 3

# Le schema de parsing (personal_info + field_confidence + toutes les sections
# repetables + warnings) est nettement plus volumineux que les autres appels :
# le budget par defaut (1024) tronquerait la reponse JSON d'un CV consequent
# et la rendrait imparsable (`_extract_json` echouerait). Les autres actions
# (resume, reformulation, amelioration) restent sur le defaut, plus rapide.
PARSE_CV_MAX_TOKENS = 8192
PARSE_CV_MAX_INPUT_CHARS = 60000


class AIError(Exception):
    """Erreur metier liee au service IA."""


class AIServiceUnavailableError(AIError):
    """Le service IA n'est pas configure, injoignable, ou a renvoye une reponse inexploitable."""


class CVTextTooLongError(AIError):
    """Le document depasse la limite explicite du parseur (jamais tronque silencieusement)."""


class AIResponseTruncatedError(AIServiceUnavailableError):
    """Le fournisseur a coupe la reponse JSON avant sa fin."""


def is_configured() -> bool:
    return settings.ai_is_configured


def _is_fallback_worthy(exc: Exception) -> bool:
    """Decide si une bascule vers le modele de secours est justifiee.

    Uniquement pour les pannes du fournisseur : debit limite (429, le cas
    reellement rencontre en usage - voir memoire de session) ou erreur serveur
    (5xx), et les problemes de connexion/timeout. Explicitement PAS pour une
    cle invalide (401/403) ou une requete malformee (400) : le modele de
    secours echouerait exactement pareil, rejouer ne sert a rien.
    """
    if isinstance(exc, APIStatusError):
        return exc.status_code == 429 or exc.status_code >= 500
    if isinstance(exc, APIConnectionError):  # couvre aussi APITimeoutError (sous-classe)
        return True
    return False


def _complete_with_model(
    system_prompt: str,
    user_content: str,
    max_tokens: int = 1024,
    temperature: float = 0.7,
) -> Tuple[str, str]:
    """Comme `_complete`, mais renvoie aussi le modele qui a effectivement repondu.

    Tente `AI_MODEL` en premier ; si l'appel echoue pour une cause imputable
    au fournisseur (`_is_fallback_worthy`) ou renvoie une reponse vide, retente
    une seule fois avec `AI_FALLBACK_MODEL` (pas de boucle de reprise : le
    modele de secours est nettement plus lent sur les generations longues, cf.
    memoire de session - inutile d'aggraver la latence en reessayant encore).
    """
    client = get_client()
    if client is None:
        raise AIServiceUnavailableError("Le service IA n'est pas configure.")

    models_to_try = [settings.AI_MODEL]
    if settings.AI_FALLBACK_MODEL and settings.AI_FALLBACK_MODEL != settings.AI_MODEL:
        models_to_try.append(settings.AI_FALLBACK_MODEL)

    last_exc: Optional[Exception] = None
    for attempt, model in enumerate(models_to_try):
        is_last_attempt = attempt == len(models_to_try) - 1
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=False,
            )
        except Exception as exc:  # pragma: no cover - depend du reseau / fournisseur
            if not is_last_attempt and _is_fallback_worthy(exc):
                logger.warning(
                    "ai fallback from=%s to=%s cause=%s", model, models_to_try[attempt + 1], type(exc).__name__
                )
                last_exc = exc
                continue
            # Certaines exceptions de SDK incluent la requete HTTP. Ne jamais
            # les formater ni joindre leur traceback : le prompt contient le CV.
            logger.error(
                "ai request_failed model=%s error_type=%s status_code=%s",
                model,
                type(exc).__name__,
                getattr(exc, "status_code", None),
            )
            raise AIServiceUnavailableError("Le service IA est momentanement indisponible.") from exc

        choice = response.choices[0] if response.choices else None
        content = choice.message.content if choice else None
        finish_reason = getattr(choice, "finish_reason", None) if choice is not None else None
        if finish_reason not in (None, "stop"):
            # Une sortie coupee ne doit jamais etre interpretee comme un JSON
            # partiel. Le flux d'import la convertit en brouillon texte avec un
            # avertissement explicite; il ne rejoue pas silencieusement un autre
            # modele en donnant l'impression que la premiere sortie etait complete.
            raise AIResponseTruncatedError(
                "La reponse JSON du service IA a ete interrompue avant une fin exploitable."
            )
        if not content or not content.strip():
            if not is_last_attempt:
                logger.warning(
                    "ai fallback from=%s to=%s cause=empty_response", model, models_to_try[attempt + 1]
                )
                continue
            raise AIServiceUnavailableError("Le service IA n'a pas retourne de reponse exploitable.")
        return content.strip(), model

    # Inatteignable en pratique (la derniere iteration leve ou renvoie
    # toujours), mais garde le typage honnete plutot qu'un `return None`.
    raise AIServiceUnavailableError("Le service IA est momentanement indisponible.") from last_exc


def _complete(system_prompt: str, user_content: str, max_tokens: int = 1024) -> str:
    content, _model = _complete_with_model(system_prompt, user_content, max_tokens=max_tokens)
    return content


def generate_summary(profile_text: str, style: str) -> str:
    return _complete(prompts.summary_system_prompt(style), profile_text)


def rewrite_text(text: str, action: str, context: Optional[str] = None) -> str:
    user_content = text if not context else "{0}\n\nContexte : {1}".format(text, context)
    return _complete(prompts.rewrite_system_prompt(action), user_content)


def improve_experience(
    job_title: str,
    company: str,
    description: str,
    missions: Optional[List[str]] = None,
    achievements: Optional[List[str]] = None,
) -> str:
    parts = ["Poste : {0}".format(job_title), "Entreprise : {0}".format(company)]
    if description:
        parts.append("Description actuelle : {0}".format(description))
    if missions:
        parts.append("Missions : {0}".format("; ".join(missions)))
    if achievements:
        parts.append("Realisations : {0}".format("; ".join(achievements)))
    return _complete(prompts.experience_improve_system_prompt(), "\n".join(parts))


def _extract_json(raw: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    raise AIServiceUnavailableError("La reponse du service IA n'a pas pu etre interpretee.")


def parse_cv_text(raw_text: str) -> Dict[str, Any]:
    if len(raw_text) > PARSE_CV_MAX_INPUT_CHARS:
        raise CVTextTooLongError(
            "Le texte extrait depasse {0} caracteres.".format(PARSE_CV_MAX_INPUT_CHARS)
        )
    content, model = _complete_with_model(
        prompts.parse_cv_system_prompt(),
        raw_text,
        max_tokens=PARSE_CV_MAX_TOKENS,
        temperature=0,
    )
    result = _extract_json(content)
    if model != settings.AI_MODEL:
        # Signale au flux d'import qu'un modele different du principal a
        # structure ce CV, pour que l'utilisateur en soit discretement
        # informe (cf. cv_import_service.build_draft) plutot que de laisser
        # croire que le modele nominal a repondu.
        result["_ai_fallback_model"] = model
    return result


def build_profile_text(
    cv: Cv,
    target_job_title: Optional[str] = None,
    sector: Optional[str] = None,
    target_job_description: Optional[str] = None,
) -> str:
    """Construit un texte de profil compact, utilise comme contexte des prompts.

    Ne contient que des donnees deja saisies par le candidat : c'est ce qui
    garantit que l'IA ne peut reformuler que des faits reels.
    """
    lines: List[str] = []
    full_name = " ".join(part for part in [cv.first_name, cv.last_name] if part)
    if full_name:
        lines.append("Candidat : {0}".format(full_name))
    if cv.headline:
        lines.append("Titre actuel : {0}".format(cv.headline))
    effective_target = target_job_title or cv.target_job_title
    if effective_target:
        lines.append("Poste vise : {0}".format(effective_target))
    if sector:
        lines.append("Secteur vise : {0}".format(sector))
    if target_job_description:
        lines.append("Description du poste vise : {0}".format(target_job_description[:1500]))
    if cv.professional_summary:
        lines.append("Resume actuel : {0}".format(cv.professional_summary))
    if cv.professional_objective:
        lines.append("Objectif professionnel : {0}".format(cv.professional_objective))
    if cv.years_experience is not None:
        lines.append("Annees d'experience : {0}".format(cv.years_experience))

    if cv.experiences:
        lines.append("Experiences :")
        for exp in cv.experiences:
            entry = "- {0} chez {1}".format(exp.job_title, exp.company)
            if exp.description:
                entry += " : {0}".format(exp.description)
            lines.append(entry)

    if cv.education_entries:
        lines.append("Formations :")
        for edu in cv.education_entries:
            lines.append("- {0}, {1}".format(edu.degree, edu.institution))

    if cv.skills:
        lines.append("Competences : {0}".format(", ".join(skill.name for skill in cv.skills)))

    return "\n".join(lines) if lines else "Aucune information de profil renseignee pour l'instant."


def generate_suggestions(
    cv: Cv,
    target_job_title: Optional[str],
    sector: Optional[str],
    target_job_description: Optional[str],
    style: Optional[str],
) -> Tuple[List[Dict[str, str]], List[str]]:
    """Fait remonter plusieurs suggestions independantes (resume + quelques
    experiences), plutot qu'un unique "méga-prompt" JSON structure : des
    appels plus petits sont moins susceptibles de depasser les delais du
    fournisseur ou de produire une reponse malformee.
    """
    suggestions: List[Dict[str, str]] = []
    flags: List[str] = []

    profile_text = build_profile_text(cv, target_job_title, sector, target_job_description)
    summary_suggestion = generate_summary(profile_text, style or "professionnel")
    suggestions.append({"target": "summary", "suggestion": summary_suggestion})

    if not cv.professional_summary:
        flags.append("Résumé professionnel absent.")

    if not cv.experiences:
        flags.append("Aucune expérience renseignée.")
    else:
        candidates = [exp for exp in cv.experiences if exp.description or exp.missions]
        for exp in candidates[:MAX_EXPERIENCES_PER_GENERATE]:
            improved = improve_experience(exp.job_title, exp.company, exp.description or "", exp.missions, exp.achievements)
            suggestions.append({"target": "experience:{0}".format(exp.order_index), "suggestion": improved})

    if len(cv.skills) < 3:
        flags.append("Moins de 3 compétences renseignées.")
    if not cv.education_entries:
        flags.append("Aucune formation renseignée.")
    if not (cv.email and cv.phone):
        flags.append("Coordonnées de contact incomplètes.")

    return suggestions, flags
