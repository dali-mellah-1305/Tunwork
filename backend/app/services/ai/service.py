"""Orchestration des appels IA : construit les prompts, appelle le
fournisseur configure, et degrade proprement (jamais de fonctionnalite
simulee) si le service n'est pas configure ou ne repond pas.
"""

import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.core.config import settings
from app.models_mongo.cv import Cv
from app.services.ai import prompts, usage_context
from app.services.ai.client import get_baseten_client, get_client, get_gemini_client, get_openrouter_client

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
    return bool(_build_attempt_chain())


class _Tier:
    """Un maillon de la chaine de fallback : un modele appelable via un client donne."""

    __slots__ = ("role", "provider", "model", "client", "stream")

    def __init__(self, role: str, provider: str, model: str, client: Any, stream: bool):
        self.role = role
        self.provider = provider
        self.model = model
        self.client = client
        self.stream = stream


def _build_attempt_chain() -> List[_Tier]:
    """Construit la chaine ordonnee : GLM-5.3, GLM-5.2, Gemini, puis OpenRouter.

    Un palier non configure est omis. Chaque palier a son propre timeout
    (voir client.py) ; des qu'un appel echoue ou depasse ce delai, le palier
    suivant prend le relais sans jamais introduire de round-robin.
    """
    chain: List[_Tier] = []

    baseten_client = get_baseten_client()
    if baseten_client is not None:
        chain.append(_Tier("primary", "baseten", settings.BASETEN_MODEL, baseten_client, stream=True))

    nvidia_client = get_client()
    if nvidia_client is not None and settings.AI_MODEL.strip():
        chain.append(_Tier("fallback", "nvidia", settings.AI_MODEL, nvidia_client, stream=False))

    gemini_client = get_gemini_client()
    if gemini_client is not None:
        chain.append(_Tier("fallback", "gemini", settings.GEMINI_MODEL, gemini_client, stream=False))

    openrouter_client = get_openrouter_client()
    if openrouter_client is not None:
        chain.append(_Tier("fallback", "openrouter", settings.OPENROUTER_MODEL, openrouter_client, stream=False))

    return chain


_TOKEN_LIMIT_ERROR_CODES = {
    "context_length_exceeded",
    "max_tokens_exceeded",
    "provider_token_limit",
    "incomplete_generation_due_to_token_limit",
}
_MODEL_UNAVAILABLE_ERROR_CODES = {
    "model_not_available",
    "model_unavailable",
    "model_overloaded",
    "unsupported_feature",
    "unsupported_model",
}


def _provider_error_code(exc: Exception) -> Optional[str]:
    """Extrait un code fournisseur sans journaliser le corps potentiellement sensible."""
    body = getattr(exc, "body", None)
    if not isinstance(body, dict):
        return None
    error = body.get("error", body)
    if not isinstance(error, dict):
        return None
    code = error.get("code") or error.get("type")
    return str(code).strip().lower() if code else None


def _fallback_reason(exc: Exception) -> Optional[str]:
    """Classifie explicitement les seules erreurs autorisant GLM-5.2.

    Les erreurs d'authentification, de validation, metier ou de programmation
    locale restent non eligibles. Un HTTP 400/422 ne bascule que si le code
    fournisseur identifie precisement une limite de tokens ou une capacite de
    modele indisponible.
    """
    if isinstance(exc, APITimeoutError):
        return "timeout"
    if isinstance(exc, APIConnectionError):
        return "network_error"
    if not isinstance(exc, APIStatusError):
        return None

    code = _provider_error_code(exc)
    if code in _TOKEN_LIMIT_ERROR_CODES:
        return code
    if code in _MODEL_UNAVAILABLE_ERROR_CODES:
        return code
    if exc.status_code == 408:
        return "timeout"
    if exc.status_code == 429:
        return "rate_limit"
    if exc.status_code in (404, 409, 410):
        return "model_unavailable"
    if exc.status_code >= 500:
        return "provider_server_error"
    return None


def _is_fallback_worthy(exc: Exception) -> bool:
    """Compatibilite interne pour les tests/appelants historiques."""
    return _fallback_reason(exc) is not None


def _usage_values(usage: Any) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    if usage is None:
        return None, None, None
    if isinstance(usage, dict):
        return usage.get("prompt_tokens"), usage.get("completion_tokens"), usage.get("total_tokens")
    return (
        getattr(usage, "prompt_tokens", None),
        getattr(usage, "completion_tokens", None),
        getattr(usage, "total_tokens", None),
    )


def _usage_outcome(finish_reason: Optional[str], content: Optional[str]) -> str:
    """Classe le sort de cette reponse pour l'enregistrement de tokens (tokens.md §4).

    Calcule avant les branches qui decident d'un repli ou d'une erreur : les
    tokens ont ete factures des que la reponse est arrivee, quel que soit le
    sort qui lui est reserve ensuite.
    """
    if finish_reason == "length":
        return "truncated"
    if finish_reason not in (None, "stop"):
        # Filtrage de contenu ou autre arret non standard : traite comme une
        # reponse interrompue, au meme titre qu'une limite de tokens.
        return "truncated"
    if not content or not content.strip():
        return "empty"
    return "success"


def _consume_stream(stream: Any) -> Tuple[str, Optional[str], Any]:
    """Agrege le flux Baseten sans exposer de contenu partiel aux routes JSON."""
    fragments: List[str] = []
    finish_reason: Optional[str] = None
    usage: Any = None
    try:
        for chunk in stream:
            chunk_usage = getattr(chunk, "usage", None)
            if chunk_usage is not None:
                usage = chunk_usage
            for choice in getattr(chunk, "choices", []) or []:
                delta = getattr(choice, "delta", None)
                content = getattr(delta, "content", None) if delta is not None else None
                if isinstance(content, str):
                    fragments.append(content)
                chunk_finish_reason = getattr(choice, "finish_reason", None)
                if chunk_finish_reason is not None:
                    finish_reason = chunk_finish_reason
    finally:
        close = getattr(stream, "close", None)
        if callable(close):
            try:
                close()
            except Exception:  # pragma: no cover - nettoyage best-effort du SDK
                pass
    return "".join(fragments), finish_reason, usage


def _read_response(tier: _Tier, response: Any) -> Tuple[Optional[str], Optional[str], Any]:
    if tier.stream:
        return _consume_stream(response)
    choice = response.choices[0] if response.choices else None
    content = choice.message.content if choice else None
    finish_reason = getattr(choice, "finish_reason", None) if choice is not None else None
    return content, finish_reason, getattr(response, "usage", None)


def _complete_with_model(
    system_prompt: str,
    user_content: str,
    max_tokens: int = 1024,
    temperature: float = 0.7,
) -> Tuple[str, str]:
    """Comme `_complete`, mais renvoie aussi le modele qui a effectivement repondu.

    Baseten/GLM-5.3-Flash est toujours prioritaire lorsqu'il est configure.
    GLM-5.2 puis Gemini ne sont appeles qu'apres une panne classifiee comme
    eligible, une limite de tokens bloquante, ou une reponse vide (deja
    consideree comme inexploitable par l'architecture existante). Le SDK de
    chaque provider effectue ses retries configures avant la bascule.
    """
    chain = _build_attempt_chain()
    if not chain:
        raise AIServiceUnavailableError("Le service IA n'est pas configure.")

    if chain[0].role == "fallback":
        logger.warning(
            "llm primary_unavailable primary_provider=baseten primary_model=%s "
            "fallback_used=true fallback_provider=%s fallback_model=%s "
            "fallback_reason=primary_not_configured",
            settings.BASETEN_MODEL,
            chain[0].provider,
            chain[0].model,
        )

    last_exc: Optional[Exception] = None
    for attempt, tier in enumerate(chain):
        is_last_attempt = attempt == len(chain) - 1
        next_label = "{0}/{1}".format(chain[attempt + 1].provider, chain[attempt + 1].model) if not is_last_attempt else None
        started_at = time.monotonic()
        try:
            create_kwargs: Dict[str, Any] = dict(
                model=tier.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=tier.stream,
            )
            if tier.provider == "baseten":
                create_kwargs.update(
                    top_p=1,
                    presence_penalty=0,
                    frequency_penalty=0,
                    stream_options={
                        "include_usage": True,
                        "continuous_usage_stats": True,
                    },
                )
            response = tier.client.chat.completions.create(**create_kwargs)
            content, finish_reason, usage = _read_response(tier, response)
        except Exception as exc:  # pragma: no cover - depend du reseau / fournisseur
            latency_ms = round((time.monotonic() - started_at) * 1000)
            fallback_reason = _fallback_reason(exc)
            if not is_last_attempt and fallback_reason is not None:
                logger.warning(
                    "llm tier_failed provider=%s model=%s "
                    "fallback_used=true fallback_target=%s fallback_reason=%s "
                    "error_type=%s status_code=%s latency_ms=%d",
                    tier.provider,
                    tier.model,
                    next_label,
                    fallback_reason,
                    type(exc).__name__,
                    getattr(exc, "status_code", None),
                    latency_ms,
                )
                last_exc = exc
                continue
            # Certaines exceptions de SDK incluent la requete HTTP. Ne jamais
            # les formater ni joindre leur traceback : le prompt contient le CV.
            logger.error(
                "llm request_failed provider=%s model=%s error_type=%s "
                "status_code=%s latency_ms=%d fallback_used=%s",
                tier.provider,
                tier.model,
                type(exc).__name__,
                getattr(exc, "status_code", None),
                latency_ms,
                str(tier.role == "fallback").lower(),
            )
            raise AIServiceUnavailableError("Le service IA est momentanement indisponible.") from exc

        latency_ms = round((time.monotonic() - started_at) * 1000)
        # Un appel fournisseur reellement execute et porteur d'un usage = un
        # enregistrement, quel que soit le sort reserve ensuite a sa reponse :
        # les tokens sont factures des maintenant. Voir tokens.md §4.
        usage_context.record(
            provider=tier.provider,
            model=tier.model,
            usage=usage,
            outcome=_usage_outcome(finish_reason, content),
            latency_ms=latency_ms,
        )
        if finish_reason == "length":
            if not is_last_attempt:
                logger.warning(
                    "llm tier_failed provider=%s model=%s "
                    "fallback_used=true fallback_target=%s "
                    "fallback_reason=incomplete_generation_due_to_token_limit "
                    "latency_ms=%d",
                    tier.provider,
                    tier.model,
                    next_label,
                    latency_ms,
                )
                continue
            raise AIResponseTruncatedError(
                "La reponse du service IA a ete interrompue par sa limite de tokens."
            )
        if finish_reason not in (None, "stop"):
            # Filtrage de contenu ou autre arret fonctionnel : ce n'est pas une
            # panne technique et ne doit pas declencher un second modele.
            raise AIResponseTruncatedError(
                "La reponse du service IA a ete interrompue avant une fin exploitable."
            )
        if not content or not content.strip():
            if not is_last_attempt:
                logger.warning(
                    "llm tier_failed provider=%s model=%s "
                    "fallback_used=true fallback_target=%s "
                    "fallback_reason=empty_response latency_ms=%d",
                    tier.provider,
                    tier.model,
                    next_label,
                    latency_ms,
                )
                continue
            raise AIServiceUnavailableError("Le service IA n'a pas retourne de reponse exploitable.")
        input_tokens, output_tokens, total_tokens = _usage_values(usage)
        logger.info(
            "llm request_succeeded provider=%s model=%s latency_ms=%d "
            "fallback_used=%s input_tokens=%s output_tokens=%s total_tokens=%s",
            tier.provider,
            tier.model,
            latency_ms,
            str(tier.role == "fallback").lower(),
            input_tokens,
            output_tokens,
            total_tokens,
        )
        return content.strip(), tier.model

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
    if model != settings.BASETEN_MODEL:
        # Signale au flux d'import qu'un modele different du primaire nominal a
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


# ---------------------------------------------------------------------------
# Boutons Contenu et Forme - propositions au format commun
# ---------------------------------------------------------------------------

# Une amelioration ne renvoie que les champs modifies, donc plus court qu'un
# parse complet ; plus large que le budget par defaut car un lot d'options
# coche peut toucher davantage de blocs a la fois.
IMPROVE_MAX_TOKENS = 6144


def _targets_for_scope(cv: Cv, sections: List[str], experience_indexes: Optional[List[int]]) -> List[str]:
    """Chemins autorises pour ce lot, deduits des sections cochees.

    C'est la borne haute de ce que le modele peut modifier : elle est calculee
    ici et non demandee au modele, et `cv_targets` la fait respecter une
    seconde fois a l'application.
    """
    wanted = set(sections)
    targets: List[str] = []

    if "headline" in wanted and cv.headline:
        targets.append("headline")
    if "summary" in wanted:
        if cv.professional_summary:
            targets.append("summary")
        if cv.professional_objective:
            targets.append("objective")

    if "experiences" in wanted:
        for exp in cv.experiences:
            if experience_indexes is not None and exp.order_index not in experience_indexes:
                continue
            if exp.description:
                targets.append("experience:{0}.description".format(exp.order_index))
            if exp.missions:
                targets.append("experience:{0}.missions".format(exp.order_index))
            if exp.achievements:
                targets.append("experience:{0}.achievements".format(exp.order_index))

    if "education" in wanted:
        for edu in cv.education_entries:
            if edu.description:
                targets.append("education:{0}.description".format(edu.order_index))

    if "projects" in wanted:
        for project in cv.projects:
            if project.description:
                targets.append("project:{0}.description".format(project.order_index))
            if project.achievements:
                targets.append("project:{0}.achievements".format(project.order_index))

    if "custom" in wanted:
        for section in cv.custom_sections:
            for entry in section.entries:
                if entry.description:
                    targets.append(
                        "custom_section:{0}.entries.{1}.description".format(
                            section.order_index, entry.order_index
                        )
                    )

    return targets


def _content_for_targets(cv: Cv, targets: List[str]) -> str:
    """Contenu actuel des chemins autorises, balise `[target] contenu`."""
    from app.services import cv_targets as targets_module

    # `model_dump()` produit exactement les cles que `cv_targets` attend
    # (experiences, education_entries, professional_summary, ...) : le modele
    # `Cv` reprend les noms de champs du document Mongo.
    document = cv.model_dump()

    blocks: List[str] = []
    for target in targets:
        try:
            value = targets_module.read_target(document, target)
        except targets_module.TargetError:
            continue
        if not value:
            continue
        if isinstance(value, list):
            rendered = " | ".join(str(item) for item in value)
        else:
            rendered = str(value)
        blocks.append("[{0}] {1}".format(target, rendered))

    return "\n".join(blocks) if blocks else "Aucun contenu disponible pour les sections choisies."


def _parse_proposals(result: Dict[str, Any], allowed: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    allowed_set = set(allowed)
    proposals: List[Dict[str, Any]] = []

    for index, item in enumerate(result.get("proposals", [])):
        if not isinstance(item, dict):
            continue
        target = item.get("target")
        if not isinstance(target, str) or target not in allowed_set:
            # Chemin hors perimetre : ignore ici, et de toute facon refuse a
            # l'application par `cv_targets`.
            continue
        if "after" not in item:
            continue
        proposals.append(
            {
                "id": "ai_{0}".format(index + 1),
                "target": target,
                "option_key": item.get("option_key"),
                "before": item.get("before"),
                "after": item.get("after"),
                "reason": item.get("reason") if isinstance(item.get("reason"), str) else None,
                "auto_applicable": False,
            }
        )

    missing = [
        {"target": entry.get("target") or "", "question": entry["question"]}
        for entry in result.get("missing_info", [])
        if isinstance(entry, dict) and isinstance(entry.get("question"), str)
    ]

    return proposals, missing


def improve(
    cv: Cv,
    kind: str,
    sections: List[str],
    option_keys: List[str],
    parameters: Dict[str, Optional[str]],
    experience_indexes: Optional[List[int]] = None,
    free_note: Optional[str] = None,
    job_description: Optional[str] = None,
    target_role: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """Produit des propositions pour l'axe Contenu (`kind="content"`) ou Forme.

    Ne modifie jamais le CV : les propositions repartent vers le candidat, qui
    choisit lesquelles appliquer (`/proposals/apply`). Reutilise aussi pour les
    boutons "Adapter a une offre" (`job_description`/`target_role`) et
    "Personnaliser" (`free_note` seul, sans aucune option cochee) : ce sont le
    meme pipeline de fond, seule l'origine de la consigne differe.
    """
    from app.services.ai import improve_options

    if kind == "content":
        fragments = improve_options.content_fragments(option_keys)
        parameter_fragment = improve_options.content_parameter_fragment
        parameter_order = ("intensity", "tone", "length")
    else:
        fragments = improve_options.form_fragments(option_keys)
        parameter_fragment = improve_options.form_parameter_fragment
        parameter_order = ("bullet_length", "vocabulary", "register")

    if job_description or target_role:
        fragments = [prompts.JOB_FIT_INSTRUCTION] + fragments

    if not fragments and not free_note:
        # Ni option cochee, ni consigne libre, ni offre a comparer : aucun appel a faire.
        return [], []

    targets = _targets_for_scope(cv, sections, experience_indexes)
    if not targets:
        return [], []

    parameter_lines = [
        line
        for line in (parameter_fragment(key, parameters.get(key)) for key in parameter_order)
        if line
    ]

    job_context = None
    if job_description or target_role:
        job_context = "\n".join(
            part
            for part in (
                "Poste vise : {0}".format(target_role) if target_role else None,
                job_description,
            )
            if part
        )

    system_prompt = prompts.improve_system_prompt(
        instructions="\n".join("- {0}".format(fragment) for fragment in fragments) or "- Aucune option specifique.",
        parameters="\n".join("- {0}".format(line) for line in parameter_lines) or "- Aucun.",
        allowed_targets="\n".join(targets),
        free_note=free_note,
        job_description=job_context,
    )

    content, _model = _complete_with_model(
        system_prompt,
        _content_for_targets(cv, targets),
        max_tokens=IMPROVE_MAX_TOKENS,
        temperature=0.3,
    )
    return _parse_proposals(_extract_json(content), targets)
