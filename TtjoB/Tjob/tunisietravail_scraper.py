#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TunisieTravail.net Scraper - Offres d'emploi
===========================================
Scraper professionnel pour extraire les offres d'emploi du site
TunisieTravail.net avec filtrage par date et pagination configurable.

Fonctionnalités :
- Extraction complète des offres (titre, entreprise, lieu, date, description, lien)
- Filtrage par date de publication
- Pagination configurable
- Export JSON + Excel
- Gestion des erreurs et retry automatique
"""

import re
import json
import time
import random
from datetime import datetime
from urllib.parse import urljoin
from pathlib import Path

try:
    import requests
    from bs4 import BeautifulSoup
    import pandas as pd
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError as e:
    print(f"Erreur d'import : {e}")
    print("Installez les dépendances : pip install requests beautifulsoup4 pandas openpyxl lxml")
    raise


# =============================================================================
# CONFIGURATION UTILISATEUR - MODIFIEZ CES PARAMÈTRES
# =============================================================================

CONFIG = {
    # Date cible au format "JJ/MM/AAAA" ou "MM/AAAA" ou "AAAA"
    # Exemples : "11/04/2026" (jour précis), "04/2026" (mois entier), "2026" (année)
    "target_date": "22/04/2026",
    
    # Nombre de pages à scraper (1 page = environ 10 offres)
    "max_pages": 4,
    
    # URL de base
    "base_url": "https://www.tunisietravail.net",
    
    # Délai entre requêtes (secondes) - pour éviter le rate limiting
    "delay": 1.5,
    
    # Timeout des requêtes HTTP (secondes)
    "timeout": 30,
    
    # Nombre de tentatives en cas d'échec
    "retries": 3,
    
    # Chemin de sauvegarde des fichiers de sortie
    "output_dir": "./output",
}


# =============================================================================
# CONSTANTES & MAPPINGS
# =============================================================================

FRENCH_MONTHS = {
    "jan": 1, "janv": 1,
    "fév": 2, "fev": 2, "févr": 2, "fevr": 2,
    "mar": 3, "mars": 3,
    "avr": 4, "avril": 4,
    "mai": 5,
    "juin": 6,
    "juil": 7, "juillet": 7,
    "août": 8, "aout": 8,
    "sept": 9, "septembre": 9,
    "oct": 10, "octobre": 10,
    "nov": 11, "novembre": 11,
    "déc": 12, "dec": 12, "décembre": 12, "decembre": 12,
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


# =============================================================================
# CLASSE PRINCIPALE DU SCRAPER
# =============================================================================

class TunisieTravailScraper:
    def __init__(self, config: dict):
        self.cfg = config
        self.session = self._create_session()
        self.results = []
        self.skipped = 0
        self.errors = 0
        
        # Créer le dossier de sortie
        Path(self.cfg["output_dir"]).mkdir(parents=True, exist_ok=True)
        
        # Parser la date cible
        self.target_date_info = self._parse_target_date(self.cfg["target_date"])
        print(f"\n{'='*60}")
        print(f"  TUNISIE TRAVAIL SCRAPER")
        print(f"{'='*60}")
        print(f"  Date cible     : {self.cfg['target_date']}")
        print(f"  Pages à scraper: {self.cfg['max_pages']}")
        print(f"  Délai requêtes : {self.cfg['delay']}s")
        print(f"{'='*60}\n")

    def _create_session(self) -> requests.Session:
        """Crée une session HTTP avec retry automatique."""
        session = requests.Session()
        session.headers.update(HEADERS)
        
        retry_strategy = Retry(
            total=self.cfg["retries"],
            backoff_factor=2,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _parse_target_date(self, date_str: str) -> dict:
        """
        Parse la date cible fournie par l'utilisateur.
        Formats acceptés : JJ/MM/AAAA, MM/AAAA, AAAA
        """
        date_str = date_str.strip()
        parts = date_str.split("/")
        
        info = {"day": None, "month": None, "year": None, "raw": date_str}
        
        if len(parts) == 3:
            # JJ/MM/AAAA
            info["day"] = int(parts[0])
            info["month"] = int(parts[1])
            info["year"] = int(parts[2])
        elif len(parts) == 2:
            # MM/AAAA
            info["month"] = int(parts[0])
            info["year"] = int(parts[1])
        elif len(parts) == 1 and parts[0].isdigit():
            # AAAA seul
            info["year"] = int(parts[0])
        else:
            raise ValueError(f"Format de date invalide : {date_str}. Utilisez JJ/MM/AAAA, MM/AAAA ou AAAA.")
        
        return info

    def _parse_french_date(self, date_text: str) -> dict:
        """
        Parse une date en français (ex: 'Avr, 2026' ou '11 Avr 2026').
        Retourne un dict avec day, month, year ou None si non trouvé.
        """
        if not date_text:
            return {"day": None, "month": None, "year": None}
        
        date_text = date_text.lower().strip().replace(",", " ").replace(".", " ")
        tokens = [t for t in date_text.split() if t]
        
        result = {"day": None, "month": None, "year": None}
        
        for token in tokens:
            # Recherche d'une année (4 chiffres)
            if token.isdigit() and len(token) == 4:
                result["year"] = int(token)
            # Recherche d'un jour (1-2 chiffres)
            elif token.isdigit() and 1 <= int(token) <= 31:
                result["day"] = int(token)
            # Recherche d'un mois en français
            else:
                for abbr, num in FRENCH_MONTHS.items():
                    if token.startswith(abbr):
                        result["month"] = num
                        break
        
        return result

    def _match_date(self, parsed_date: dict) -> bool:
        """
        Vérifie si une date extraite correspond à la date cible.
        """
        target = self.target_date_info
        
        # Si on a un jour précis dans la cible
        if target["day"] is not None:
            if parsed_date["day"] != target["day"]:
                return False
        
        # Si on a un mois dans la cible
        if target["month"] is not None:
            if parsed_date["month"] != target["month"]:
                return False
        
        # Si on a une année dans la cible
        if target["year"] is not None:
            if parsed_date["year"] != target["year"]:
                return False
        
        # Si aucune info n'a pu être extraite de la date, on accepte par défaut
        # (l'utilisateur pourra filtrer manuellement)
        if parsed_date["month"] is None and parsed_date["year"] is None:
            return True
        
        return True

    def _fetch(self, url: str) -> BeautifulSoup | None:
        """
        Effectue une requête HTTP et retourne un objet BeautifulSoup.
        Gère les erreurs avec retry intégré.
        """
        try:
            time.sleep(self.cfg["delay"] + random.uniform(0, 0.5))
            resp = self.session.get(url, timeout=self.cfg["timeout"])
            resp.raise_for_status()
            resp.encoding = "utf-8"
            return BeautifulSoup(resp.text, "html.parser")
        except requests.exceptions.RequestException as e:
            print(f"    [ERREUR] Échec requête {url} : {e}")
            self.errors += 1
            return None
        except Exception as e:
            print(f"    [ERREUR] Unexpected error for {url} : {e}")
            self.errors += 1
            return None

    def _extract_job_from_card(self, card, page_url: str) -> dict | None:
        """
        Extrait les informations de base d'une carte d'offre depuis la page de listing.
        """
        try:
            # Le lien de l'offre
            link_tag = card.find("a", href=re.compile(r"https?://www\.tunisietravail\.net/"))
            if not link_tag:
                return None
            
            url = link_tag.get("href", "").strip()
            if not url or url == page_url:
                # Parfois l'URL peut être relative
                url = urljoin(self.cfg["base_url"], url)
            
            # Le titre
            title = link_tag.get_text(strip=True)
            
            # La date (badge bleu souvent présent)
            date_tag = card.find("span", class_=re.compile(r"date|time|badge", re.I))
            date_text = ""
            if date_tag:
                date_text = date_tag.get_text(strip=True)
            
            # Recherche alternative de date dans le texte environnant
            if not date_text:
                # Chercher dans les éléments précédents ou dans le texte complet de la carte
                full_text = card.get_text(" ", strip=True)
                # Pattern pour trouver des dates comme "Avr, 2026" ou "11 Avr 2026"
                date_patterns = [
                    r"\b(Jan|Fév|Fev|Mar|Avr|Mai|Juin|Juil|Août|Aout|Sept|Oct|Nov|Déc|Dec)[\.\w]*\s*,?\s*\d{4}\b",
                    r"\b\d{1,2}\s+(Jan|Fév|Fev|Mar|Avr|Mai|Juin|Juil|Août|Aout|Sept|Oct|Nov|Déc|Dec)[\.\w]*\s*\d{4}\b",
                ]
                for pattern in date_patterns:
                    match = re.search(pattern, full_text, re.IGNORECASE)
                    if match:
                        date_text = match.group(0)
                        break
            
            # Extrait / résumé
            excerpt = ""
            # Chercher le texte après le lien qui n'est pas un autre lien
            for sibling in link_tag.next_siblings:
                text = sibling.get_text(strip=True) if hasattr(sibling, "get_text") else str(sibling).strip()
                if text and text not in ["Détail ››", "››"]:
                    excerpt = text
                    break
            
            # Si pas d'extrait trouvé, chercher dans tout le conteneur
            if not excerpt:
                all_text = card.get_text(" ", strip=True)
                # Nettoyer le texte pour enlever le titre et les liens "Détail"
                excerpt = all_text.replace(title, "").replace("Détail ››", "").replace("››", "").strip()
            
            return {
                "url": url,
                "title": title,
                "date_text": date_text,
                "excerpt": excerpt[:500],  # On garde un résumé court pour la liste
            }
        except Exception as e:
            print(f"    [WARN] Erreur extraction carte : {e}")
            return None

    def _scrape_detail_page(self, job_info: dict) -> dict:
        """
        Visite la page détaillée d'une offre et extrait toutes les informations.
        """
        url = job_info["url"]
        print(f"    → Détail : {url[:80]}...")
        
        soup = self._fetch(url)
        if not soup:
            return {**job_info, "scraped": False, "error": "Page inaccessible"}
        
        try:
            # --- TITRE ---
            title = job_info["title"]
            h1 = soup.find("h1")
            if h1:
                title = h1.get_text(strip=True)
            
            # --- CATÉGORIES / TAGS ---
            categories = []
            # Les catégories sont souvent des liens après le titre, dans la zone article
            cat_container = soup.find("div", class_=re.compile(r"entry-meta|meta|tags", re.I))
            if cat_container:
                for cat_link in cat_container.find_all("a"):
                    cat_text = cat_link.get_text(strip=True)
                    if cat_text and cat_text not in categories:
                        categories.append(cat_text)
            
            # Alternative : chercher les liens de catégories spécifiques dans l'article
            article = soup.find("article") or soup.find("div", class_=re.compile(r"content|entry", re.I))
            if article:
                for link in article.find_all("a", href=re.compile(r"/category/")):
                    cat_text = link.get_text(strip=True)
                    if cat_text and cat_text not in categories and len(cat_text) < 50:
                        categories.append(cat_text)
            
            # --- ENTREPRISE ---
            company = "Non précisé"
            # L'entreprise est souvent mentionnée dans les premiers paragraphes
            # Pattern courant : "XXX recrute" ou "XXX, groupe YYY, recrute"
            content_text = article.get_text("\n", strip=True) if article else soup.get_text("\n", strip=True)
            
            # Chercher "Notre Entreprise :" ou "Entreprise :"
            company_match = re.search(r"(?:Notre Entreprise|Entreprise)\s*:?\s*\n?\s*([A-Z][A-Za-z0-9\s&.'-]+)", content_text)
            if company_match:
                company = company_match.group(1).strip()
            else:
                # Chercher dans les premières lignes
                lines = [l.strip() for l in content_text.split("\n") if l.strip()]
                for i, line in enumerate(lines[:10]):
                    if "recrute" in line.lower() and len(line) > 10:
                        # Extraire la partie avant "recrute"
                        parts = line.lower().split("recrute")
                        if parts[0]:
                            company = parts[0].strip().rstrip(",").title()
                            break
            
            # --- LIEU ---
            location = "Non précisé"
            location_patterns = [
                r"Ville\s*[›>]\s*([A-Za-zÀ-ÿ0-9\s,.'-]+)",
                r"Lieu\s*[›:]\s*([A-Za-zÀ-ÿ0-9\s,.'-]+)",
                r"Localisation\s*[›:]\s*([A-Za-zÀ-ÿ0-9\s,.'-]+)",
            ]
            for pattern in location_patterns:
                loc_match = re.search(pattern, content_text, re.IGNORECASE)
                if loc_match:
                    location = loc_match.group(1).strip().rstrip("Tel").rstrip("/").strip()
                    break
            
            # --- TÉLÉPHONE ---
            phone = ""
            phone_match = re.search(r"Tel\s*/?\s*Fax\s*[›>]\s*([0-9\s/\-]+)", content_text, re.IGNORECASE)
            if phone_match:
                phone = phone_match.group(1).strip().replace(" ", "").replace("/", " / ")
            
            # --- ADRESSE ---
            address = ""
            addr_match = re.search(r"Adresse\s*[›>]\s*([A-Za-zÀ-ÿ0-9\s,.'-/]+)", content_text, re.IGNORECASE)
            if addr_match:
                address = addr_match.group(1).strip()
            
            # --- DESCRIPTION COMPLÈTE ---
            # Essayer d'extraire le contenu principal de l'article
            description = ""
            if article:
                # Enlever les sidebars, footers, et éléments non pertinents
                for unwanted in article.find_all(["div", "section"], class_=re.compile(r"sidebar|related|share|comment|footer|navigation|pagination", re.I)):
                    unwanted.decompose()
                
                # Récupérer tout le texte
                description = article.get_text("\n", strip=True)
                
                # Nettoyer les lignes vides multiples
                lines = [l for l in description.split("\n") if l.strip()]
                description = "\n".join(lines)
            
            if not description:
                description = content_text
            
            # --- DATE EXACTE (depuis les métas ou le contenu) ---
            exact_date = job_info.get("date_text", "")
            
            # Chercher dans les meta tags WordPress
            meta_date = soup.find("meta", property="article:published_time")
            if meta_date and meta_date.get("content"):
                try:
                    dt = datetime.fromisoformat(meta_date["content"].replace("Z", "+00:00"))
                    exact_date = dt.strftime("%d/%m/%Y")
                except Exception:
                    pass
            
            # Chercher un pattern de date dans le texte
            if not exact_date:
                date_patterns = [
                    r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b",
                    r"\b(\d{1,2})\s+(Jan|Fév|Fev|Mar|Avr|Mai|Juin|Juil|Août|Aout|Sept|Oct|Nov|Déc|Dec)[a-z]*\s+(\d{4})\b",
                ]
                for pattern in date_patterns:
                    dmatch = re.search(pattern, content_text, re.IGNORECASE)
                    if dmatch:
                        exact_date = dmatch.group(0)
                        break
            
            # --- RÉFÉRENCE ---
            reference = ""
            # Chercher un ID numérique dans l'URL (WordPress l'utilise souvent)
            ref_match = re.search(r"-(\d+)/?$", url)
            if ref_match:
                reference = ref_match.group(1)
            
            # --- LIEN POSTULER ---
            apply_links = []
            for link in soup.find_all("a", href=True):
                href = link.get("href", "")
                text = link.get_text(strip=True).lower()
                if any(k in text for k in ["postuler", "inscrire", "envoyer", "cv", "candidature", "send your resumes"]):
                    apply_links.append({"text": link.get_text(strip=True), "url": href})
            
            return {
                "url": url,
                "title": title,
                "company": company,
                "location": location,
                "address": address,
                "phone": phone,
                "date": exact_date,
                "reference": reference,
                "categories": categories,
                "description": description,
                "apply_links": apply_links,
                "scraped": True,
                "error": None,
            }
            
        except Exception as e:
            print(f"    [ERREUR] Extraction détail échouée : {e}")
            self.errors += 1
            return {
                **job_info,
                "scraped": True,
                "error": str(e),
                "description": "Erreur lors de l'extraction",
            }

    def _find_job_cards(self, soup: BeautifulSoup) -> list:
        """
        Trouve toutes les cartes d'offres dans une page de listing.
        """
        cards = []
        
        # Stratégie 1 : articles WordPress
        articles = soup.find_all("article")
        if articles:
            cards.extend(articles)
        
        # Stratégie 2 : divs avec classes typiques de post/job
        if not cards:
            for cls_pattern in [r"post", r"job", r"entry", r"offer", r"card", r"article"]:
                divs = soup.find_all("div", class_=re.compile(cls_pattern, re.I))
                cards.extend(divs)
        
        # Stratégie 3 : conteneurs ayant un lien vers une offre
        if not cards:
            seen = set()
            for link in soup.find_all("a", href=re.compile(r"tunisietravail\.net/[^/]+-\d+/?$")):
                parent = link.find_parent(["div", "article", "li", "section"])
                if parent and parent not in seen:
                    seen.add(parent)
                    cards.append(parent)
        
        # Filtrer les doublons et les éléments trop petits (probablement pas des offres)
        filtered = []
        seen_urls = set()
        for card in cards:
            link = card.find("a", href=re.compile(r"tunisietravail\.net"))
            if link:
                url = link.get("href", "")
                if url and url not in seen_urls:
                    # Vérifier que ce n'est pas un lien de navigation/catégorie
                    if not re.search(r"/category/|/page/|/recruiter/|/users/|/contact", url):
                        seen_urls.add(url)
                        filtered.append(card)
        
        return filtered

    def scrape_page(self, page_num: int) -> list:
        """
        Scrape une page de listing et retourne les offres filtrées par date.
        """
        if page_num == 1:
            url = self.cfg["base_url"] + "/"
        else:
            url = f"{self.cfg['base_url']}/page/{page_num}/"
        
        print(f"\n[PAGE {page_num}] {url}")
        print("-" * 50)
        
        soup = self._fetch(url)
        if not soup:
            print("    [SKIP] Page inaccessible")
            return []
        
        cards = self._find_job_cards(soup)
        print(f"    {len(cards)} offre(s) trouvée(s) sur la page")
        
        matched_jobs = []
        for i, card in enumerate(cards, 1):
            job_info = self._extract_job_from_card(card, url)
            if not job_info:
                continue
            
            # Vérifier la date
            parsed_date = self._parse_french_date(job_info.get("date_text", ""))
            if not self._match_date(parsed_date):
                self.skipped += 1
                continue  # Offre ne correspond pas à la date cible
            
            print(f"    [{i}/{len(cards)}] ✓ {job_info['title'][:60]}...")
            
            # Scraper la page détaillée pour obtenir toutes les infos
            detailed = self._scrape_detail_page(job_info)
            
            if detailed.get("scraped"):
                matched_jobs.append(detailed)
            else:
                print(f"        ⚠ Échec extraction détail, conservation infos basiques")
                matched_jobs.append(job_info)
        
        print(f"    → {len(matched_jobs)} offre(s) retenue(s) après filtrage date")
        return matched_jobs

    def run(self) -> list:
        """
        Lance le scraping sur le nombre de pages configuré.
        """
        print(f"\n▶ Démarrage du scraping...\n")
        start_time = time.time()
        
        for page in range(1, self.cfg["max_pages"] + 1):
            jobs = self.scrape_page(page)
            self.results.extend(jobs)
            
            # Si aucune offre trouvée sur cette page, on continue quand même
            # (la date cible peut apparaître sur les pages suivantes)
        
        elapsed = time.time() - start_time
        
        print(f"\n{'='*60}")
        print(f"  SCRAPING TERMINÉ")
        print(f"{'='*60}")
        print(f"  Offres extraites : {len(self.results)}")
        print(f"  Offres ignorées (date) : {self.skipped}")
        print(f"  Erreurs : {self.errors}")
        print(f"  Temps écoulé : {elapsed:.1f}s")
        print(f"{'='*60}\n")
        
        return self.results

    def save_results(self):
        """
        Sauvegarde les résultats dans plusieurs formats.
        """
        if not self.results:
            print("[INFO] Aucun résultat à sauvegarder.")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        date_label = self.cfg["target_date"].replace("/", "-")
        base_name = f"offres_{date_label}_{timestamp}"
        out_dir = Path(self.cfg["output_dir"])
        
        # --- 1. JSON ---
        json_path = out_dir / f"{base_name}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        print(f"[OK] JSON  : {json_path}")
        
        # --- 2. Excel (XLSX) ---
        try:
            # Préparer les données pour le DataFrame
            flat_data = []
            for job in self.results:
                flat_data.append({
                    "Référence": job.get("reference", ""),
                    "Titre": job.get("title", ""),
                    "Entreprise": job.get("company", ""),
                    "Lieu": job.get("location", ""),
                    "Adresse": job.get("address", ""),
                    "Téléphone": job.get("phone", ""),
                    "Date": job.get("date", ""),
                    "Catégories": ", ".join(job.get("categories", [])),
                    "URL": job.get("url", ""),
                    "Description": job.get("description", ""),
                    "Liens postuler": " | ".join([l["url"] for l in job.get("apply_links", [])]),
                    "Erreur": job.get("error", ""),
                })
            
            df = pd.DataFrame(flat_data)
            excel_path = out_dir / f"{base_name}.xlsx"
            
            with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
                df.to_excel(writer, sheet_name="Offres", index=False)
                
                # Auto-ajustement des colonnes
                worksheet = writer.sheets["Offres"]
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if cell.value:
                                max_length = max(max_length, len(str(cell.value)))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 80)
                    worksheet.column_dimensions[column_letter].width = adjusted_width
                
                # Format spécial pour la colonne Description (retours à la ligne)
                for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
                    for cell in row:
                        cell.alignment = cell.alignment.copy(wrapText=True)
            
            print(f"[OK] Excel : {excel_path}")
        except Exception as e:
            print(f"[WARN] Export Excel échoué : {e}")
            # Fallback CSV
            csv_path = out_dir / f"{base_name}.csv"
            df.to_csv(csv_path, index=False, encoding="utf-8-sig")
            print(f"[OK] CSV   : {csv_path}")
        
        # --- 3. Résumé texte ---
        summary_path = out_dir / f"{base_name}_resume.txt"
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(f"TUNISIE TRAVAIL - OFFRES D'EMPLOI\n")
            f.write(f"Date cible : {self.cfg['target_date']}\n")
            f.write(f"Total : {len(self.results)} offre(s)\n")
            f.write("="*80 + "\n\n")
            for i, job in enumerate(self.results, 1):
                f.write(f"{i}. {job.get('title', 'Sans titre')}\n")
                f.write(f"   Entreprise : {job.get('company', 'N/A')}\n")
                f.write(f"   Lieu       : {job.get('location', 'N/A')}\n")
                f.write(f"   Date       : {job.get('date', 'N/A')}\n")
                f.write(f"   URL        : {job.get('url', 'N/A')}\n")
                f.write(f"   Référence  : {job.get('reference', 'N/A')}\n")
                desc = job.get('description', '')
                f.write(f"   Description:\n   {desc[:500]}...\n")
                f.write("-"*80 + "\n\n")
        print(f"[OK] Résumé : {summary_path}")
        
        print(f"\n📁 Tous les fichiers sont dans : {out_dir.absolute()}")


def main():
    scraper = TunisieTravailScraper(CONFIG)
    scraper.run()
    scraper.save_results()


if __name__ == "__main__":
    main()
