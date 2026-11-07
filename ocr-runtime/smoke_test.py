"""Smoke test sans donnees personnelles pour le service PaddleOCR local."""

from __future__ import annotations

import argparse
import base64
import io
import json
import sys
import urllib.error
import urllib.request

from PIL import Image, ImageDraw


def _synthetic_cv() -> bytes:
    image = Image.new("RGB", (1200, 600), "white")
    draw = ImageDraw.Draw(image)
    draw.text((60, 45), "JEAN DUPONT - DEVELOPPEUR", fill="black")
    draw.text((60, 125), "CONTACT\njean.dupont@example.test\nParis, France", fill="black")
    draw.text(
        (500, 125),
        "EXPERIENCE\nIngenieur logiciel - Exemple SAS\n2022-05 - 2025-03",
        fill="black",
    )
    draw.text((60, 390), "COMPETENCES\nPython\nPostgreSQL", fill="black")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8080/ocr")
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()

    payload = {
        "file": base64.b64encode(_synthetic_cv()).decode("ascii"),
        "fileType": 1,
        "correctOrientation": True,
    }
    request = urllib.request.Request(
        args.url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            body = json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Echec du smoke test: {exc}", file=sys.stderr)
        return 1

    if body.get("errorCode", 0) not in (0, None):
        print(f"Erreur du runtime PaddleOCR: {body.get('errorCode')}", file=sys.stderr)
        return 1

    pages = body.get("pages") or []
    if not pages:
        print("Le runtime PaddleOCR n'a retourne aucune page.", file=sys.stderr)
        return 1

    # `lines` (moteur pp-ocr, defaut) ou `blocks` (moteur vl-1.5).
    item_count = sum(len(page.get("lines") or page.get("blocks") or []) for page in pages)
    if item_count == 0:
        print("Le runtime PaddleOCR n'a reconnu aucun texte.", file=sys.stderr)
        return 1

    print(f"PaddleOCR ({body.get('engine')}) repond: {len(pages)} page(s), {item_count} element(s) reconnu(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
