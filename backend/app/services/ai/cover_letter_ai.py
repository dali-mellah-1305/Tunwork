"""Appel du modele et traitement de la reponse pour les lettres de motivation.

Couche intermediaire entre le moteur de prompts (`cover_letter_prompts`, pur) et
les routes : elle appelle le fournisseur UNIQUEMENT via `ai_service.complete_json`
(repli de modele, budget de temps et suivi des tokens deja geres), puis valide et
nettoie la reponse. Les fonctions `parse_*` sont pures et testables sans reseau.

Une reponse hors schema, vide, trop courte ou contenant des placeholders leve
`AIInvalidJSONError` (traduite en 503 par la route) : elle n'est jamais renvoyee telle quelle.
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.schemas.cover_letter import BODY_MAX, CLOSING_MAX, SALUTATION_MAX, SUBJECT_MAX
from app.services.ai import cover_letter_prompts as prompts
from app.services.ai import service as ai_service
from app.services.ai.service import AIInvalidJSONError

MIN_BODY_WORDS = 40
MIN_REFINED_WORDS = 15
MAX_PARAGRAPHS = 12

_PLACEHOLDER_RE = re.compile(r"\[[^\]\n]{2,60}\]")
_MARKDOWN_PREFIX_RE = re.compile(r"^\s*(?:#{1,6}\s+|[-*•]\s+|\d+[.)]\s+)")
_MARKDOWN_EMPHASIS_RE = re.compile(r"(\*\*|__|`)")
_WHITESPACE_RE = re.compile(r"[ \t]+")
# Formule de politesse repliee par erreur dans le corps (le modele la repete parfois dans `paragraphs`).
_CLOSING_FORMULA_RE = re.compile(
    r"agr[ée]er|salutations distingu|veuillez accepter|yours (?:sincerely|faithfully)|kind regards|best regards",
    re.IGNORECASE,
)
_CLOSING_PARAGRAPH_MAX_CHARS = 300


@dataclass(frozen=True)
class LetterContent:
    subject: str
    salutation: str
    body: str
    closing: str


def _provider_options(schema: Dict[str, Any], name: str) -> Dict[str, Any]:
    options: Dict[str, Any] = {"response_format": {"type": "json_schema", "json_schema": {"name": name, "schema": schema}}}
    effort = settings.COVER_LETTER_REASONING_EFFORT.strip()
    if effort:
        options["reasoning_effort"] = effort
    return options


def _clean_line(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    text = _MARKDOWN_EMPHASIS_RE.sub("", value)
    return " ".join(text.split())[:limit].strip()


def _clean_paragraphs(raw: Any) -> List[str]:
    if not isinstance(raw, list):
        raise AIInvalidJSONError("La lettre generee est mal formee.")
    paragraphs: List[str] = []
    for item in raw[:MAX_PARAGRAPHS]:
        if not isinstance(item, str):
            continue
        text = _MARKDOWN_EMPHASIS_RE.sub("", _MARKDOWN_PREFIX_RE.sub("", item))
        text = _WHITESPACE_RE.sub(" ", text.replace("\r", "")).strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def _body_from(paragraphs: List[str], min_words: int) -> str:
    body = "\n\n".join(paragraphs)
    if len(body.split()) < min_words:
        raise AIInvalidJSONError("La lettre generee est trop courte.")
    if len(body) > BODY_MAX:
        raise AIInvalidJSONError("La lettre generee est trop longue.")
    if _PLACEHOLDER_RE.search(body):
        raise AIInvalidJSONError("La lettre generee contient des champs a completer.")
    return body


def _move_trailing_closing(paragraphs: List[str], closing: str) -> Tuple[List[str], str]:
    """Retire du corps une formule de politesse finale (elle appartient a `closing`), sans la perdre.

    Si `closing` est vide ou n'en est qu'un fragment (ex. "Madame, Monsieur, l'expression..."), le paragraphe
    retire devient la formule de politesse complete ; si `closing` est deja complet ou identique, il est conserve.
    """
    if len(paragraphs) < 2:
        return paragraphs, closing
    last = paragraphs[-1]
    if len(last) > _CLOSING_PARAGRAPH_MAX_CHARS or not _CLOSING_FORMULA_RE.search(last):
        return paragraphs, closing
    if not closing or (closing in last and len(closing) < len(last)):
        closing = last
    return paragraphs[:-1], closing


def parse_generation(raw: Dict[str, Any], language: str) -> LetterContent:
    """Valide et nettoie la reponse de generation. La formule d'appel/de politesse manquante est completee."""
    subject = _clean_line(raw.get("subject"), SUBJECT_MAX)
    if not subject:
        raise AIInvalidJSONError("La lettre generee n'a pas d'objet.")
    paragraphs, closing = _move_trailing_closing(
        _clean_paragraphs(raw.get("paragraphs")), _clean_line(raw.get("closing"), CLOSING_MAX)
    )
    body = _body_from(paragraphs, MIN_BODY_WORDS)
    salutation = _clean_line(raw.get("salutation"), SALUTATION_MAX) or prompts.default_salutation(language)
    closing = closing or prompts.default_closing(language)
    for line in (subject, salutation, closing):
        if _PLACEHOLDER_RE.search(line):
            raise AIInvalidJSONError("La lettre generee contient des champs a completer.")
    return LetterContent(subject=subject, salutation=salutation, body=body, closing=closing)


def parse_refinement(raw: Dict[str, Any]) -> str:
    # Une retouche ne touche que le corps : une formule de politesse ajoutee par le modele est simplement retiree.
    paragraphs, _closing = _move_trailing_closing(_clean_paragraphs(raw.get("paragraphs")), "-")
    return _body_from(paragraphs, MIN_REFINED_WORDS)


def generate(context: prompts.CoverLetterContext) -> LetterContent:
    """Genere une lettre complete. A appeler sous `usage_context.track` ET apres reservation du quota."""
    system_prompt, user_content = prompts.build_generation_prompt(context)
    raw = ai_service.complete_json(
        system_prompt,
        user_content,
        max_tokens=settings.COVER_LETTER_MAX_TOKENS,
        temperature=0.7,
        **_provider_options(prompts.LETTER_RESPONSE_SCHEMA, "cover_letter"),
    )
    return parse_generation(raw, context.language)


def refine(
    action: str,
    tone: Optional[str],
    language: str,
    current_body: str,
    context: Optional[prompts.CoverLetterContext],
) -> str:
    """Retouche le corps courant de la lettre et renvoie le nouveau corps."""
    system_prompt, user_content = prompts.build_refine_prompt(action, tone, language, current_body, context)
    raw = ai_service.complete_json(
        system_prompt,
        user_content,
        max_tokens=settings.COVER_LETTER_MAX_TOKENS,
        temperature=0.5,
        **_provider_options(prompts.REFINE_RESPONSE_SCHEMA, "cover_letter_refine"),
    )
    return parse_refinement(raw)
