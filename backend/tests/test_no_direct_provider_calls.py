"""Garde-fou : aucun appel fournisseur IA cote client, aucun secret IA tracke.

Le navigateur ne doit connaitre que les endpoints internes `/api/...` ; les
credentials LLM sont resolus uniquement cote backend. Le test ne fait aucun
appel reseau et n'affiche jamais la valeur d'un secret detecte (chemin et
numero de ligne seulement).
"""

import re
from pathlib import Path
from typing import Iterator, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
_EXCLUDED_DIRS = {"node_modules", ".next", "__pycache__", "venv", ".venv", ".pytest_cache"}

_FRONTEND_DIRS = ("app", "components", "context", "hooks", "services", "styles", "types", "utils")
_FRONTEND_SUFFIXES = {".ts", ".tsx", ".js", ".jsx", ".mjs"}

_PROVIDER_URL_RE = re.compile(
    r"generativelanguage\.googleapis\.com|aistudio\.google|openai\.com/v1|api\.anthropic\.com"
)
_PUBLIC_ENV_RE = re.compile(r"NEXT_PUBLIC_\w*(GEMINI|OPENAI|ANTHROPIC|AI_|LLM)", re.IGNORECASE)
_SECRET_RE = re.compile(r"AIza[0-9A-Za-z_\-]{30,}|AQ\.Ab[0-9A-Za-z_\-]{20,}")


def _is_excluded(path: Path) -> bool:
    return any(part in _EXCLUDED_DIRS or part.startswith(".venv") for part in path.parts)


def _files(base: Path, suffixes: set) -> Iterator[Path]:
    if not base.exists():
        return
    for path in base.rglob("*"):
        if path.is_file() and path.suffix in suffixes and not _is_excluded(path.relative_to(base)):
            yield path


def _frontend_files() -> Iterator[Path]:
    frontend = ROOT / "frontend"
    for name in _FRONTEND_DIRS:
        yield from _files(frontend / name, _FRONTEND_SUFFIXES)
    config = frontend / "next.config.mjs"
    if config.exists():
        yield config


def _backend_files() -> Iterator[Path]:
    yield from _files(ROOT / "backend" / "app", {".py"})


def _matches(paths: Iterator[Path], pattern: "re.Pattern[str]") -> List[Tuple[str, int]]:
    found: List[Tuple[str, int]] = []
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, start=1):
            if pattern.search(line):
                found.append((str(path.relative_to(ROOT)), number))
    return found


def test_frontend_never_calls_an_ai_provider_directly():
    assert _matches(_frontend_files(), _PROVIDER_URL_RE) == []


def test_frontend_exposes_no_public_ai_environment_variable():
    assert _matches(_frontend_files(), _PUBLIC_ENV_RE) == []


def test_no_provider_secret_in_tracked_application_code():
    assert _matches(_frontend_files(), _SECRET_RE) == []
    assert _matches(_backend_files(), _SECRET_RE) == []


def test_backend_provider_url_only_declared_in_settings():
    hits = _matches(_backend_files(), re.compile(r"generativelanguage\.googleapis\.com"))
    assert {path.replace("\\", "/") for path, _ in hits} <= {"backend/app/core/config.py"}
