#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Keejob.com Job Scraper
======================
Scrape les offres d'emploi du site Keejob.com (Tunisie).

Usage:
    python keejob_scraper.py              # Scrape toutes les pages
    python keejob_scraper.py --pages 5    # Limite à 5 pages
    python keejob_scraper.py --output ./  # Dossier de sortie personnalisé

Auteur: Assistant IA
Date: 2026-04-23
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime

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
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9",
}


def clean_text(text: str) -> str:
    """Nettoie les espaces et retours à la ligne superflus."""
    if not text:
        return ""
    return " ".join(text.split())


def scrape_page(page_url: str) -> list[dict]:
    """
    Scrape une page de listes d'offres.

    Args:
        page_url: URL de la page à scraper.

    Returns:
        Liste de dictionnaires contenant les données des offres.
    """
    response = requests.get(page_url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    jobs = []
    articles = soup.find_all("article")

    for article in articles:
        job: dict = {}

        # --- Titre & URL ---
        title_link = article.select_one("h2 a")
        if title_link:
            job["title"] = clean_text(title_link.get_text())
            href = title_link.get("href", "")
            job["url"] = f"https://www.keejob.com{href}" if href.startswith("/") else href
            match = re.search(r"/offres-emploi/(\d+)/", href)
            job["id"] = match.group(1) if match else None

        # --- Entreprise ---
        company_link = article.select_one('p a[href*="/companies/"]')
        if company_link:
            job["company"] = clean_text(company_link.get_text())
            chref = company_link.get("href", "")
            job["company_url"] = (
                f"https://www.keejob.com{chref}" if chref.startswith("/") else chref
            )

        # --- Tags (secteur, contrat, salaire) ---
        tag_spans = article.select("span.inline-flex.items-center")
        job["tags"] = []
        job["industry"] = None
        job["contract_type"] = None
        job["salary"] = None

        for tag in tag_spans:
            text = clean_text(tag.get_text())
            if not text:
                continue
            job["tags"].append(text)

            lowered = text.lower()
            contract_keywords = [
                "cdi", "cdd", "sivp", "stage", "freelance",
                "intérim", "saisonnier", "pfe",
            ]
            if any(kw in lowered for kw in contract_keywords):
                job["contract_type"] = text
            elif "tnd" in lowered or ("-" in text and any(c.isdigit() for c in text)):
                job["salary"] = text
            else:
                job["industry"] = text

        # --- Description ---
        desc = article.select_one("p.leading-relaxed")
        if desc:
            job["description"] = clean_text(desc.get_text())

        # --- Lieu & Date ---
        info_divs = article.select("div.flex.items-center.whitespace-nowrap")
        job["location"] = None
        job["date"] = None

        for div in info_divs:
            text = clean_text(div.get_text())
            lowered = text.lower()
            months = [
                "janvier", "février", "mars", "avril", "mai", "juin",
                "juillet", "août", "septembre", "octobre", "novembre", "décembre",
            ]
            if any(m in lowered for m in months) or any(
                w in lowered for w in ["aujourd'hui", "hier"]
            ):
                job["date"] = text
            else:
                job["location"] = text

        # --- Logo entreprise ---
        logo = article.select_one('img[alt*="logo"]')
        if logo:
            src = logo.get("src", "")
            job["company_logo"] = (
                f"https://www.keejob.com{src}" if src.startswith("/") else src
            )

        if job.get("title"):
            jobs.append(job)

    return jobs


def scrape_all(base_url: str = BASE_URL, max_pages: int | None = None) -> list[dict]:
    """
    Scrape toutes les pages d'offres.

    Args:
        base_url: URL de base.
        max_pages: Nombre maximum de pages (None = illimité).

    Returns:
        Liste complète des offres scrapées.
    """
    all_jobs: list[dict] = []
    page = 1

    while True:
        url = f"{base_url}?page={page}" if page > 1 else base_url
        print(f"  [Page {page}] {url}")

        try:
            jobs = scrape_page(url)
        except requests.RequestException as exc:
            print(f"    ✗ Erreur réseau : {exc}")
            break

        if not jobs:
            print(f"    → Plus d'offres.")
            break

        all_jobs.extend(jobs)
        print(f"    ✓ {len(jobs)} offres récupérées (total : {len(all_jobs)})")

        if max_pages and page >= max_pages:
            print(f"    → Limite de {max_pages} page(s) atteinte.")
            break

        page += 1
        time.sleep(1)  # Respecter le serveur

    return all_jobs


def save_csv(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format CSV."""
    if not jobs:
        return

    flat = []
    for job in jobs:
        flat.append(
            {
                "ID": job.get("id", ""),
                "Titre": job.get("title", ""),
                "Entreprise": job.get("company", ""),
                "Secteur": job.get("industry", ""),
                "Type_Contrat": job.get("contract_type", ""),
                "Salaire": job.get("salary", ""),
                "Lieu": job.get("location", ""),
                "Date_Publication": job.get("date", ""),
                "Description": job.get("description", ""),
                "URL": job.get("url", ""),
                "URL_Entreprise": job.get("company_url", ""),
                "Logo_Entreprise": job.get("company_logo", ""),
                "Tags": ", ".join(job.get("tags", [])),
            }
        )

    with open(filepath, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=flat[0].keys())
        writer.writeheader()
        writer.writerows(flat)

    print(f"  ✓ CSV  → {filepath}")


def save_json(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format JSON."""
    flat = []
    for job in jobs:
        flat.append(
            {
                "ID": job.get("id", ""),
                "Titre": job.get("title", ""),
                "Entreprise": job.get("company", ""),
                "Secteur": job.get("industry", ""),
                "Type_Contrat": job.get("contract_type", ""),
                "Salaire": job.get("salary", ""),
                "Lieu": job.get("location", ""),
                "Date_Publication": job.get("date", ""),
                "Description": job.get("description", ""),
                "URL": job.get("url", ""),
                "URL_Entreprise": job.get("company_url", ""),
                "Logo_Entreprise": job.get("company_logo", ""),
                "Tags": job.get("tags", []),
            }
        )

    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(flat, fh, indent=2, ensure_ascii=False)

    print(f"  ✓ JSON → {filepath}")


def print_stats(jobs: list[dict]) -> None:
    """Affiche des statistiques rapides."""
    if not jobs:
        return

    print("\n" + "=" * 60)
    print("STATISTIQUES")
    print("=" * 60)

    # Contrats
    contracts: dict[str, int] = {}
    for job in jobs:
        ct = job.get("contract_type") or "Non spécifié"
        contracts[ct] = contracts.get(ct, 0) + 1

    print("\nPar type de contrat :")
    for ct, cnt in sorted(contracts.items(), key=lambda x: -x[1]):
        print(f"  {ct:<25} : {cnt}")

    # Lieux (top 10)
    locations: dict[str, int] = {}
    for job in jobs:
        loc = job.get("location") or "Non spécifié"
        loc_clean = loc.split(",")[0].strip() if "," in loc else loc.strip()
        locations[loc_clean] = locations.get(loc_clean, 0) + 1

    print("\nTop 10 lieux :")
    for loc, cnt in sorted(locations.items(), key=lambda x: -x[1])[:10]:
        print(f"  {loc:<25} : {cnt}")

    # Secteurs (top 10)
    industries: dict[str, int] = {}
    for job in jobs:
        ind = job.get("industry") or "Non spécifié"
        industries[ind] = industries.get(ind, 0) + 1

    print("\nTop 10 secteurs :")
    for ind, cnt in sorted(industries.items(), key=lambda x: -x[1])[:10]:
        print(f"  {ind:<25} : {cnt}")

    salaried = sum(1 for j in jobs if j.get("salary"))
    print(f"\nOffres avec salaire indiqué : {salaried} / {len(jobs)}")
    print("=" * 60)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scraper d'offres d'emploi Keejob.com",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples :
  %(prog)s                    Scrape toutes les offres
  %(prog)s --pages 3          Limite à 3 pages (~45 offres)
  %(prog)s --output ./data    Sauvegarde dans ./data
        """,
    )
    parser.add_argument(
        "--pages", type=int, default=None, metavar="N",
        help="Nombre maximum de pages à scraper (défaut : toutes)",
    )
    parser.add_argument(
        "--output", type=str, default=".", metavar="DIR",
        help="Dossier de sortie (défaut : courant)",
    )
    args = parser.parse_args()

    out_dir = os.path.abspath(args.output)
    os.makedirs(out_dir, exist_ok=True)

    print("=" * 60)
    print("KEEJOB.COM - SCRAPER D'OFFRES D'EMPLOI")
    print("=" * 60)
    print(f"Dossier de sortie : {out_dir}")
    if args.pages:
        print(f"Limite de pages : {args.pages}")
    print()

    jobs = scrape_all(max_pages=args.pages)

    if not jobs:
        print("\n✗ Aucune offre trouvée.")
        return 1

    # Sauvegardes
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_csv(jobs, os.path.join(out_dir, f"keejob_offres_{timestamp}.csv"))
    save_json(jobs, os.path.join(out_dir, f"keejob_offres_{timestamp}.json"))

    # Stats
    print_stats(jobs)

    print(f"\n✓ Extraction terminée : {len(jobs)} offres sauvegardées.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
