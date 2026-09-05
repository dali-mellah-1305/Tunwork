#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Keejob Scraper — Offres d'emploi Tunisie
=========================================
Scraper avancé qui :
  • Visite chaque page d'offre pour extraire la DESCRIPTION COMPLÈTE
  • Filtre les offres par DATE DE PUBLICATION (configurable)
  • Parcourt un nombre de pages configurable
  • Sauvegarde en CSV + JSON

Usage :
    python keejob_scraper_final.py --date 23/04/2026 --pages 3
    python keejob_scraper_final.py --date 11/04/2026 --pages 5 --output ./mes_jobs

Auteur : Assistant IA
Date   : 2026-04-23
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_URL = "https://www.keejob.com/offres-emploi/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}

MONTHS_FR = {
    "janvier": 1,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def clean_text(text: str) -> str:
    """Normalise les espaces et sauts de ligne."""
    if not text:
        return ""
    return " ".join(text.split())


def parse_french_date(date_str: str) -> datetime | None:
    """
    Convertit une date française en datetime.
    Supporte : '23 avril 2026', "aujourd'hui", 'hier'
    """
    if not date_str:
        return None

    date_str = clean_text(date_str).lower()

    # Mots-clés relatifs
    if "aujourd'hui" in date_str:
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if "hier" in date_str:
        return (datetime.now() - timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    # Format : "23 avril 2026"
    match = re.match(r"(\d{1,2})\s+([a-zéûîôêâù]+)\s+(\d{4})", date_str)
    if match:
        day, month_str, year = int(match.group(1)), match.group(2), int(match.group(3))
        month = MONTHS_FR.get(month_str)
        if month:
            return datetime(year, month, day)

    return None


def parse_target_date(date_str: str) -> datetime:
    """Parse la date cible au format JJ/MM/AAAA."""
    try:
        day, month, year = map(int, date_str.split("/"))
        return datetime(year, month, day)
    except ValueError:
        raise ValueError(f"Date invalide : {date_str}. Format attendu : JJ/MM/AAAA")


# ---------------------------------------------------------------------------
# Scraping
# ---------------------------------------------------------------------------
def scrape_list_page(page_url: str) -> list[str]:
    """
    Récupère les URLs des offres depuis une page de liste.

    Returns:
        Liste d'URLs d'offres d'emploi.
    """
    resp = requests.get(page_url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    urls = []
    for article in soup.find_all("article"):
        link = article.select_one('h2 a[href*="/offres-emploi/"]')
        if link:
            href = link["href"]
            full = f"https://www.keejob.com{href}" if href.startswith("/") else href
            urls.append(full)

    return urls


def scrape_job_detail(url: str) -> dict:
    """
    Scrape la page détail d'une offre.

    Returns:
        Dict avec titre, entreprise, date, lieu, contrat, salaire,
        expérience, niveau d'études, description complète, etc.
    """
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    job = {
        "url": url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    # --- Titre ---
    h1 = soup.find("h1")
    job["title"] = clean_text(h1.get_text()) if h1 else None

    # --- Entreprise ---
    cl = soup.select_one('a[href*="/companies/"]')
    job["company"] = clean_text(cl.get_text()) if cl else None

    # --- Détails (date, lieu, contrat, salaire, etc.) ---
    mapping = {
        "Date de publication": "date",
        "Lieu de travail": "location",
        "Type de contrat": "contract_type",
        "Salaire proposé": "salary",
        "Expérience requise": "experience",
        "Niveau d'études": "education_level",
        "Référence": "reference",
        "Disponibilité": "availability",
    }

    for label, key in mapping.items():
        elem = soup.find(string=lambda t: t and t.strip() == label)
        if elem and elem.parent:
            nxt = elem.parent.find_next_sibling()
            if nxt:
                job[key] = clean_text(nxt.get_text())

    # --- Description complète ---
    desc_h2 = soup.find("h2", string=lambda t: t and "Description" in t)
    if desc_h2 and desc_h2.parent:
        container = desc_h2.parent.find_next_sibling()
        if container:
            parts = []
            for tag in container.find_all(
                ["p", "li", "h3", "h4", "strong", "em"], recursive=True
            ):
                txt = clean_text(tag.get_text())
                if txt:
                    parts.append(txt)
            job["description_full"] = (
                "\n".join(parts)
                if parts
                else clean_text(container.get_text())
            )
        else:
            job["description_full"] = None
    else:
        job["description_full"] = None

    return job


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def save_csv(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format CSV."""
    if not jobs:
        return

    rows = []
    for job in jobs:
        rows.append(
            {
                "Reference": job.get("reference", ""),
                "Titre": job.get("title", ""),
                "Entreprise": job.get("company", ""),
                "Lieu": job.get("location", ""),
                "Date_Publication": job.get("date", ""),
                "Type_Contrat": job.get("contract_type", ""),
                "Salaire": job.get("salary", ""),
                "Experience": job.get("experience", ""),
                "Niveau_Etudes": job.get("education_level", ""),
                "Disponibilite": job.get("availability", ""),
                "Description_Complete": job.get("description_full", ""),
                "URL": job.get("url", ""),
                "Scraped_At": job.get("scraped_at", ""),
            }
        )

    with open(filepath, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"  ✓ CSV  → {filepath}")


def save_json(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format JSON."""
    rows = []
    for job in jobs:
        rows.append(
            {
                "Reference": job.get("reference", ""),
                "Titre": job.get("title", ""),
                "Entreprise": job.get("company", ""),
                "Lieu": job.get("location", ""),
                "Date_Publication": job.get("date", ""),
                "Type_Contrat": job.get("contract_type", ""),
                "Salaire": job.get("salary", ""),
                "Experience": job.get("experience", ""),
                "Niveau_Etudes": job.get("education_level", ""),
                "Disponibilite": job.get("availability", ""),
                "Description_Complete": job.get("description_full", ""),
                "URL": job.get("url", ""),
                "Scraped_At": job.get("scraped_at", ""),
            }
        )

    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, ensure_ascii=False)

    print(f"  ✓ JSON → {filepath}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scraper d'offres Keejob.com — Description complète + filtre par date",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples :
  %(prog)s --date 23/04/2026 --pages 3
  %(prog)s --date 11/04/2026 --pages 5 --output ./resultats
  %(prog)s --date 23/04/2026 --pages 10 --output /mnt/data
        """,
    )
    parser.add_argument(
        "--date",
        type=str,
        required=True,
        metavar="JJ/MM/AAAA",
        help="Date cible de publication (format : JJ/MM/AAAA)",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=3,
        metavar="N",
        help="Nombre de pages à scraper (défaut : 3, ~15 offres/page)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=".",
        metavar="DIR",
        help="Dossier de sortie (défaut : répertoire courant)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.3,
        metavar="SEC",
        help="Délai entre requêtes en secondes (défaut : 0.3)",
    )
    args = parser.parse_args()

    # --- Validation ---
    try:
        target_dt = parse_target_date(args.date)
    except ValueError as exc:
        print(f"✗ {exc}")
        return 1

    out_dir = os.path.abspath(args.output)
    os.makedirs(out_dir, exist_ok=True)

    # --- Header ---
    print("=" * 65)
    print("KEEJOB SCRAPER — Offres d'emploi Tunisie")
    print("=" * 65)
    print(f"Date cible      : {args.date}")
    print(f"Pages à scraper : {args.pages}")
    print(f"Délai requêtes  : {args.delay}s")
    print(f"Dossier sortie  : {out_dir}")
    print("=" * 65)

    # --- Scraping ---
    matched_jobs: list[dict] = []
    total_checked = 0

    for page_num in range(1, args.pages + 1):
        page_url = f"{BASE_URL}?page={page_num}" if page_num > 1 else BASE_URL

        try:
            offer_urls = scrape_list_page(page_url)
        except requests.RequestException as exc:
            print(f"\n[Page {page_num}] ✗ Erreur réseau : {exc}")
            continue

        if not offer_urls:
            print(f"\n[Page {page_num}] → Plus d'offres.")
            break

        print(f"\n[Page {page_num}/{args.pages}] {len(offer_urls)} offres trouvées")

        for url in offer_urls:
            total_checked += 1
            try:
                job = scrape_job_detail(url)
                pub_date = parse_french_date(job.get("date", ""))

                if pub_date and pub_date.date() == target_dt.date():
                    matched_jobs.append(job)
                    title = job.get("title", "N/A") or "N/A"
                    print(f"  ✓ {title[:55]}")

                time.sleep(args.delay)

            except requests.RequestException:
                continue
            except Exception as exc:
                print(f"  ✗ Erreur : {exc}")
                continue

    # --- Résultat ---
    print(f"\n{'=' * 65}")
    print(f"RÉSULTAT")
    print(f"{'=' * 65}")
    print(f"Offres trouvées   : {len(matched_jobs)}")
    print(f"Offres vérifiées  : {total_checked}")
    print(f"Taux de match     : {len(matched_jobs)/total_checked*100:.1f}%" if total_checked else "N/A")

    if not matched_jobs:
        print(f"\nAucune offre trouvée pour le {args.date}.")
        return 0

    # --- Export ---
    safe_date = args.date.replace("/", "-")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    csv_path = os.path.join(out_dir, f"keejob_offres_{safe_date}_{ts}.csv")
    json_path = os.path.join(out_dir, f"keejob_offres_{safe_date}_{ts}.json")

    save_csv(matched_jobs, csv_path)
    save_json(matched_jobs, json_path)

    # --- Statistiques ---
    contracts: dict[str, int] = {}
    cities: dict[str, int] = {}
    for job in matched_jobs:
        ct = job.get("contract_type") or "Non spécifié"
        contracts[ct] = contracts.get(ct, 0) + 1

        loc = job.get("location") or "Non spécifié"
        city = loc.split(",")[0].strip() if "," in loc else loc.strip()
        cities[city] = cities.get(city, 0) + 1

    print(f"\n{'=' * 65}")
    print("RÉPARTITION PAR CONTRAT")
    print(f"{'=' * 65}")
    for ct, cnt in sorted(contracts.items(), key=lambda x: -x[1]):
        print(f"  {ct:<25} : {cnt}")

    print(f"\n{'=' * 65}")
    print("TOP VILLES")
    print(f"{'=' * 65}")
    for city, cnt in sorted(cities.items(), key=lambda x: -x[1])[:10]:
        print(f"  {city:<25} : {cnt}")

    print(f"\n✓ Extraction terminée avec succès !")
    return 0


if __name__ == "__main__":
    sys.exit(main())
