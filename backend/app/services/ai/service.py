"""Orchestration des appels IA : construit les prompts, appelle le
fournisseur configure, et degrade proprement (jamais de fonctionnalite
simulee) si le service n'est pas configure ou ne repond pas.
"""

import base64
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.core.config import settings
from app.models_mongo.cv import Cv
from app.services import pipeline_timing
from app.services.ai import prompts, usage_context
from app.services.ai.client import get_gemini_clients

logger = logging.getLogger("tunwork.ai")

# Le schema de parsing (personal_info + field_confidence + toutes les sections
# repetables + warnings) est nettement plus volumineux que les autres appels :
# le budget par defaut (1024) tronquerait la reponse JSON d'un CV consequent
# et la rendrait imparsable (`_extract_json` echouerait). Les autres actions
# (resume, reformulation, amelioration) restent sur le defaut, plus rapide.
# Relevee de 8192 : un CV de 2-3 pages avec une preuve par valeur depasse
# couramment 6 000 tokens de sortie (reponse tronquee observee).
PARSE_CV_MAX_TOKENS = 16384
PARSE_CV_MAX_INPUT_CHARS = 60000


class AIError(Exception):
    """Erreur metier liee au service IA."""


class AIServiceUnavailableError(AIError):
    """Le service IA n'est pas configure, injoignable, ou a renvoye une reponse inexploitable."""


class CVTextTooLongError(AIError):
    """Le document depasse la limite explicite du parseur (jamais tronque silencieusement)."""


class AIResponseTruncatedError(AIServiceUnavailableError):
    """Le fournisseur a coupe la reponse JSON avant sa fin."""


class AIInvalidJSONError(AIServiceUnavailableError):
    """La reponse n'est pas un objet JSON : eligible a l'unique relance du parsing de CV."""


# Marge gardee sous l'echeance globale d'un import pour la validation et
# l'ecriture MongoDB qui suivent l'appel LLM.
_PIPELINE_MARGIN_SECONDS = 2.0


def is_configured() -> bool:
    return bool(_build_attempt_chain())


class _Tier:
    """Un maillon de la chaine de fallback : un modele appelable via un client donne."""

    __slots__ = ("role", "provider", "model", "client", "stream", "key_index")

    def __init__(self, role: str, provider: str, model: str, client: Any, stream: bool, key_index: int = 0):
        self.role = role
        self.provider = provider
        self.model = model
        self.client = client
        self.stream = stream
        # Position de la cle dans le pool : seule information journalisee sur la cle.
        self.key_index = key_index


def _build_attempt_chain() -> List[_Tier]:
    """Construit la chaine ordonnee a la maniere de Cavi : modeles x cles.

    Chaque modele (GEMINI_MODEL puis GEMINI_FALLBACK_MODELS) est essaye avec
    chaque cle du pool avant de passer au modele suivant. Sans cle, la chaine
    est vide. La bascule reste classifiee (`_fallback_reason`), jamais un
    round-robin.
    """
    clients = get_gemini_clients()
    chain: List[_Tier] = []
    for model in settings.gemini_models:
        for key_index, client in enumerate(clients):
            role = "primary" if not chain else "fallback"
            chain.append(_Tier(role, "gemini", model, client, stream=False, key_index=key_index))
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
    """Classifie explicitement les seules erreurs autorisant un modele de repli.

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


_MODEL_LEVEL_REASONS = (
    {"provider_server_error", "model_unavailable"} | _TOKEN_LIMIT_ERROR_CODES | _MODEL_UNAVAILABLE_ERROR_CODES
)
# Pannes du modele lui-meme (surcharge, indisponibilite) qui declenchent une mise a l'ecart temporaire. Les limites
# de tokens en sont exclues : elles dependent de la requete, pas de la sante du modele.
_COOLDOWN_REASONS = {"provider_server_error", "model_unavailable"} | _MODEL_UNAVAILABLE_ERROR_CODES

# modele -> instant (time.monotonic) jusqu'auquel il est ecarte. Etat du processus : volontairement non partage.
_model_cooldowns: Dict[str, float] = {}


def _start_cooldown(model: str) -> None:
    seconds = settings.GEMINI_MODEL_COOLDOWN_SECONDS
    if seconds > 0:
        _model_cooldowns[model] = time.monotonic() + seconds


def _models_in_cooldown(models: List[str]) -> set:
    """Modeles encore ecartes parmi `models` ; jamais tous (sinon aucun appel ne serait tente)."""
    now = time.monotonic()
    cooling = {model for model in set(models) if _model_cooldowns.get(model, 0.0) > now}
    return set() if cooling >= set(models) else cooling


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
    """Agrege un flux sans exposer de contenu partiel aux routes JSON."""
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
    user_content: Any,
    max_tokens: int = 1024,
    temperature: float = 0.7,
    *,
    call_timeout: Optional[float] = None,
    chain_budget: Optional[float] = None,
    **extra_create_kwargs: Any,
) -> Tuple[str, str]:
    """Comme `_complete`, mais renvoie aussi le modele qui a effectivement repondu.

    GEMINI_MODEL est toujours essaye en premier, avec chaque cle du pool. Les
    paliers suivants ne sont appeles qu'apres une panne classifiee comme
    eligible, une limite de tokens bloquante, ou une reponse vide (deja
    consideree comme inexploitable par l'architecture existante). Une cle
    rejetee (401/403) bascule sur la cle suivante. L'ensemble reste borne par
    GEMINI_CHAIN_BUDGET_SECONDS (ou `chain_budget`), chaque appel par
    GEMINI_TIMEOUT_SECONDS (ou `call_timeout`). `user_content` est un texte, ou
    une liste de parties OpenAI (texte + image).
    """
    chain = _build_attempt_chain()
    if not chain:
        raise AIServiceUnavailableError("Le service IA n'est pas configure.")
    budget_seconds = settings.GEMINI_CHAIN_BUDGET_SECONDS if chain_budget is None else chain_budget
    per_call_seconds = float(settings.GEMINI_TIMEOUT_SECONDS if call_timeout is None else call_timeout)

    chain_started_at = time.monotonic()
    last_exc: Optional[Exception] = None
    # Modeles ecartes apres une panne du MODELE (surcharge 5xx, indisponible,
    # limite de tokens, reponse vide) : une autre cle du meme modele
    # echouerait pareil et consommerait le budget (observe : 503 "high demand"
    # repetes sur chaque cle). Seules les pannes de CLE (429, 401/403) passent
    # a la cle suivante du meme modele. Un timeout ou une erreur reseau
    # essaie aussi la cle suivante, dans la limite du budget total.
    skipped_models: set = _models_in_cooldown([tier.model for tier in chain])

    def _following(attempt_index: int) -> Tuple[Optional[_Tier], Optional[str]]:
        following = next((t for t in chain[attempt_index + 1:] if t.model not in skipped_models), None)
        label = "{0}/{1}#key{2}".format(following.provider, following.model, following.key_index) if following else None
        return following, label

    for attempt, tier in enumerate(chain):
        if tier.model in skipped_models:
            continue
        next_tier, next_label = _following(attempt)
        is_last_attempt = next_tier is None
        remaining = budget_seconds - (time.monotonic() - chain_started_at)
        # Dans un import de CV borne (pipeline_timing), l'echeance globale prime.
        pipeline_remaining = pipeline_timing.remaining_seconds()
        if pipeline_remaining is not None:
            remaining = min(remaining, pipeline_remaining - _PIPELINE_MARGIN_SECONDS)
        if remaining <= 0:
            logger.error(
                "llm chain_budget_exhausted provider=%s next_model=%s key_index=%d budget_s=%d",
                tier.provider, tier.model, tier.key_index, budget_seconds,
            )
            raise AIServiceUnavailableError("Le service IA est momentanement indisponible.") from last_exc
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
                timeout=min(per_call_seconds, remaining),
                **extra_create_kwargs,
            )
            response = tier.client.chat.completions.create(**create_kwargs)
            content, finish_reason, usage = _read_response(tier, response)
        except Exception as exc:  # pragma: no cover - depend du reseau / fournisseur
            latency_ms = round((time.monotonic() - started_at) * 1000)
            fallback_reason = _fallback_reason(exc)
            if (fallback_reason is None and next_tier is not None and next_tier.key_index != tier.key_index
                    and isinstance(exc, APIStatusError) and exc.status_code in (401, 403)):
                # Cle du pool revoquee ou invalide : une autre cle peut repondre.
                fallback_reason = "key_rejected"
            if fallback_reason in _MODEL_LEVEL_REASONS:
                skipped_models.add(tier.model)
                if fallback_reason in _COOLDOWN_REASONS:
                    _start_cooldown(tier.model)
                next_tier, next_label = _following(attempt)
                is_last_attempt = next_tier is None
            if not is_last_attempt and fallback_reason is not None:
                logger.warning(
                    "llm tier_failed provider=%s model=%s key_index=%d "
                    "fallback_used=true fallback_target=%s fallback_reason=%s "
                    "error_type=%s status_code=%s latency_ms=%d",
                    tier.provider,
                    tier.model,
                    tier.key_index,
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
        if finish_reason == "length" or not content or not content.strip():
            # Limite de tokens ou reponse vide : propre au modele, pas a la cle.
            skipped_models.add(tier.model)
            next_tier, next_label = _following(attempt)
            is_last_attempt = next_tier is None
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


def _complete(
    system_prompt: str,
    user_content: str,
    max_tokens: int = 1024,
    temperature: float = 0.7,
    **extra_create_kwargs: Any,
) -> str:
    content, _model = _complete_with_model(
        system_prompt, user_content, max_tokens=max_tokens, temperature=temperature, **extra_create_kwargs
    )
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
    raise AIInvalidJSONError("La reponse du service IA n'a pas pu etre interpretee.")


def complete_text(system_prompt: str, user_content: str, *, max_tokens: int = 1024, temperature: float = 0.7) -> str:
    """API publique : reponse texte via la chaine canonique (repli, budget, suivi des tokens)."""
    return _complete(system_prompt, user_content, max_tokens=max_tokens, temperature=temperature)


def complete_json(
    system_prompt: str,
    user_content: str,
    *,
    max_tokens: int,
    temperature: float = 0.7,
    **extra_create_kwargs: Any,
) -> Dict[str, Any]:
    """API publique : reponse JSON (objet) via la chaine canonique.

    `extra_create_kwargs` (ex. `response_format`, `reasoning_effort`) est transmis tel quel
    au fournisseur. Leve `AIServiceUnavailableError` si la reponse n'est pas un objet JSON.
    """
    return _extract_json(
        _complete(
            system_prompt, user_content, max_tokens=max_tokens, temperature=temperature, **extra_create_kwargs
        )
    )


def _parse_cv_request_options() -> Dict[str, Any]:
    """Schema JSON impose au fournisseur, et effort de raisonnement si configure."""
    options: Dict[str, Any] = {
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "cv_import", "schema": prompts.PARSE_CV_RESPONSE_SCHEMA},
        }
    }
    if settings.GEMINI_PARSE_REASONING_EFFORT.strip():
        options["reasoning_effort"] = settings.GEMINI_PARSE_REASONING_EFFORT.strip()
    return options


def parse_cv_text(raw_text: str, correction: Optional[str] = None) -> Dict[str, Any]:
    """Un appel LLM structurant le CV ; `correction` = retour de validation pour l'unique relance."""
    if len(raw_text) > PARSE_CV_MAX_INPUT_CHARS:
        raise CVTextTooLongError(
            "Le texte extrait depasse {0} caracteres.".format(PARSE_CV_MAX_INPUT_CHARS)
        )
    system_prompt = prompts.parse_cv_system_prompt()
    if correction:
        # Hors des balises du document : c'est une consigne, pas une donnee.
        system_prompt += (
            "\n\nCORRECTION OBLIGATOIRE : ta reponse precedente a ete rejetee par la validation "
            "du schema ({0}). Renvoie l'objet JSON complet en respectant ces contraintes.".format(correction)
        )
    # Le texte du CV est une DONNEE : delimite pour que le prompt systeme puisse
    # demander au modele de ne jamais y obeir. Une balise fermante forgee dans
    # le document est neutralisee (le contenu reste lisible).
    safe_text = raw_text.replace("</document_ocr>", "[/document_ocr]")
    content, model = _complete_with_model(
        system_prompt,
        "<document_ocr>\n{0}\n</document_ocr>".format(safe_text),
        max_tokens=PARSE_CV_MAX_TOKENS,
        temperature=0,
        call_timeout=settings.GEMINI_PARSE_TIMEOUT_SECONDS,
        **_parse_cv_request_options(),
    )
    result = _extract_json(content)
    if model != settings.GEMINI_MODEL:
        # Signale au flux d'import qu'un modele different du primaire nominal a
        # structure ce CV, pour que l'utilisateur en soit discretement
        # informe (cf. cv_import_service.build_draft) plutot que de laisser
        # croire que le modele nominal a repondu.
        result["_ai_fallback_model"] = model
    return result


def transcribe_page_image(image_jpeg: bytes) -> Tuple[List[Dict[str, str]], Any, str]:
    """OCR par vision d'une page : blocs `{label, text}` dans l'ordre de lecture, boite brute
    de la photo d'identite (`photo_box`, a valider par l'appelant) et modele utilise.

    Passe par la chaine canonique (repli modeles/cles, budget, suivi des tokens).
    Ne journalise jamais l'image ni le texte reconnu.
    """
    options: Dict[str, Any] = {
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "cv_ocr", "schema": prompts.OCR_VISION_RESPONSE_SCHEMA},
        }
    }
    if settings.GEMINI_PARSE_REASONING_EFFORT.strip():
        options["reasoning_effort"] = settings.GEMINI_PARSE_REASONING_EFFORT.strip()
    data_url = "data:image/jpeg;base64," + base64.b64encode(image_jpeg).decode("ascii")
    content, model = _complete_with_model(
        prompts.ocr_vision_system_prompt(),
        [
            {"type": "text", "text": "Transcris cette page de CV."},
            {"type": "image_url", "image_url": {"url": data_url}},
        ],
        max_tokens=PARSE_CV_MAX_TOKENS,
        temperature=0,
        call_timeout=settings.OCR_VISION_TIMEOUT_SECONDS,
        chain_budget=settings.OCR_VISION_BUDGET_SECONDS,
        **options,
    )
    result = _extract_json(content)
    blocks = result.get("blocks")
    if not isinstance(blocks, list):
        raise AIInvalidJSONError("La transcription ne contient pas de blocs.")
    valid_blocks = [block for block in blocks if isinstance(block, dict) and isinstance(block.get("text"), str)]
    return valid_blocks, result.get("photo_box"), model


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
