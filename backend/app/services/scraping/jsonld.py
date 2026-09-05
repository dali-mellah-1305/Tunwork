"""Extraction de donnees structuees JSON-LD (schema.org `JobPosting`).

Chemin d'extraction prioritaire (voir plan_scraping.md section 3) : plus
stable qu'un selecteur CSS, car il s'agit d'un contrat public que le site
source a interet a maintenir pour son propre referencement. Verifie
empiriquement present sur les pages detail TuniJobs le 2026-08-29.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from selectolax.parser import HTMLParser

logger = logging.getLogger("tunwork.scraping")


def _repair_invalid_escapes(raw: str) -> str:
    """Corrige la malformation constatee en production sur TunisieTravail (Tjob.md section 21) :
    son generateur JSON-LD (WordPress) echappe les apostrophes en `\\'` dans les
    descriptions ("n\\'hesitez"...), une sequence invalide en JSON strict (seules
    `\\"`, `\\\\`, `\\/`, `\\n`, `\\r`, `\\t`, `\\b`, `\\f`, `\\uXXXX` le sont).
    Ne remplace que cette sequence precise, jamais les echappements valides.
    """
    return raw.replace("\\'", "'")


def _iter_json_ld_blocks(html: str) -> List[Any]:
    tree = HTMLParser(html)
    blocks: List[Any] = []
    for node in tree.css('script[type="application/ld+json"]'):
        raw = node.text(deep=True) or ""
        raw = raw.strip()
        if not raw:
            continue
        try:
            blocks.append(json.loads(raw))
            continue
        except json.JSONDecodeError:
            pass
        # Repli : certains sites emettent un JSON-LD techniquement invalide
        # (voir docstring de _repair_invalid_escapes) - un bloc reellement
        # illisible meme apres reparation est journalise puis ignore, comme
        # avant, plutot que de faire echouer toute la page.
        try:
            blocks.append(json.loads(_repair_invalid_escapes(raw)))
        except json.JSONDecodeError:
            logger.debug("scraping.jsonld.parse_error snippet=%s", raw[:200])
            continue
    return blocks


def _iter_candidates(block: Any):
    """Aplati les formes possibles d'un document JSON-LD : objet seul, liste, `@graph`."""
    if isinstance(block, list):
        for item in block:
            yield from _iter_candidates(item)
    elif isinstance(block, dict):
        if "@graph" in block and isinstance(block["@graph"], list):
            for item in block["@graph"]:
                yield from _iter_candidates(item)
        else:
            yield block


def _matches_type(node: Dict[str, Any], type_name: str) -> bool:
    node_type = node.get("@type")
    if isinstance(node_type, list):
        return type_name in node_type
    return node_type == type_name


def extract_job_posting(html: str) -> Optional[Dict[str, Any]]:
    """Retourne le premier objet `JobPosting` trouve dans le HTML, ou `None`."""
    for posting in extract_all_job_postings(html):
        return posting
    return None


def extract_all_job_postings(html: str) -> List[Dict[str, Any]]:
    """Retourne tous les objets `JobPosting` trouves dans le HTML.

    Utile sur une page de listing qui embarquerait un `ItemList` de plusieurs
    `JobPosting` (certains sites le font pour leur propre referencement).
    Base commune d'`extract_job_posting()`, utilisee par les sources dont la
    page detail expose un `JobPosting` unique (voir `sources/tunijobs.py`,
    `sources/tunisietravail.py`).
    """
    postings: List[Dict[str, Any]] = []
    for block in _iter_json_ld_blocks(html):
        for candidate in _iter_candidates(block):
            if isinstance(candidate, dict) and _matches_type(candidate, "JobPosting"):
                postings.append(candidate)
    return postings
