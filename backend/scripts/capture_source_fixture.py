"""Capture une page reelle en fixture HTML pour les tests de scraping.

Usage :
    cd backend
    venv/Scripts/python.exe -m scripts.capture_source_fixture <url> <destination>

Exemple (re-capturer TunisieTravail si sa structure change) :

    venv/Scripts/python.exe -m scripts.capture_source_fixture \\
        https://www.tunisietravail.net/ \\
        tests/fixtures/scraping/tunisietravail_listing.html

Ne tente AUCUN contournement de protection : si la page est bloquee
(challenge anti-bot, 403 persistant), l'echec est simplement rapporte.
Apres capture, ouvrir la fixture, verifier sa structure reelle et mettre a
jour les selecteurs de la source concernee (voir `sources/`) en consequence -
la fixture devient alors la reference des tests.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.scraping.errors import ScrapingError, SourceBlockedError  # noqa: E402
from app.services.scraping.http import HttpFetcher  # noqa: E402


def run(url: str, destination: str) -> int:
    with HttpFetcher() as fetcher:
        try:
            result = fetcher.get(url)
        except SourceBlockedError as exc:
            print(f"Page bloquee par une protection anti-bot : {exc}")
            return 2
        except ScrapingError as exc:
            print(f"Echec de recuperation : {exc}")
            return 3

    if result.status_code >= 400:
        print(f"HTTP {result.status_code} sur {url} - rien n'a ete enregistre.")
        return 4

    destination_path = Path(destination)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    destination_path.write_text(result.text, encoding="utf-8")
    print(f"Page enregistree dans {destination_path} ({len(result.text)} caracteres).")
    print("A faire ensuite : verifier la structure reelle et corriger les selecteurs de la source concernee.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python -m scripts.capture_source_fixture <url> <destination>")
        raise SystemExit(1)
    raise SystemExit(run(sys.argv[1], sys.argv[2]))
