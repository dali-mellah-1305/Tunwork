import time
import requests
from datetime import datetime
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .base import BaseScraper
from .parser import parse_listing_page, parse_detail_page, parse_french_date


class KeejobScraper(BaseScraper):
    BASE_URL = "https://www.keejob.com/offres-emploi/"

    @property
    def source_name(self) -> str:
        return "Keejob"

    def __init__(self, delay=0.3, timeout=30, max_retries=3):
        self.delay = delay
        self.timeout = timeout
        self._is_stopped = False

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9",
        })
        retry = Retry(
            total=max_retries,
            read=max_retries,
            connect=max_retries,
            backoff_factor=0.3,
            status_forcelist=(500, 502, 504),
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def stop(self):
        self._is_stopped = True

    def _get(self, url):
        """GET avec gestion d'erreur."""
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp

    def _parse_target_date(self, date_filter):
        """Convertit JJ/MM/AAAA en date Python."""
        try:
            day, month, year = map(int, date_filter.strip().split("/"))
            return datetime(year, month, day).date()
        except Exception:
            return None

    def _parse_detail_date(self, date_str):
        if not date_str:
            return None
        date_str = date_str.strip()
        try:
            return datetime.strptime(date_str, "%d/%m/%Y").date()
        except Exception:
            pass
        try:
            return datetime.strptime(date_str, "%d-%m-%Y").date()
        except Exception:
            pass
        parsed = parse_french_date(date_str)
        if parsed:
            return parsed.date()
        return None

    def scrape(self, pages=3, date_filter=None, detail_mode=True,
               on_progress=None) -> list[dict]:
        """
        Point d'entrée principal.

        Stratégie en 2 phases quand date_filter est fourni :
          Phase 1 — Listing rapide : collecte URL + date depuis les pages de liste.
          Phase 2 — Détails       : ne visite que les offres qui correspondent à la date.

        Sans filtre de date :
          - detail_mode=True  → visite toutes les pages de détail (lent, complet)
          - detail_mode=False → listing uniquement (rapide)
        """
        self._is_stopped = False
        target_date = None

        if date_filter and date_filter.strip():
            target_date = self._parse_target_date(date_filter)
            if target_date is None:
                if on_progress:
                    on_progress(0, 1, "Erreur: Format de date invalide. Utilisez JJ/MM/AAAA.")
                return []

        if target_date and detail_mode:
            return self._scrape_two_phase(pages, target_date, on_progress)
        elif target_date and not detail_mode:
            return self._scrape_listing_only(pages, target_date, on_progress)
        elif not target_date and detail_mode:
            return self._scrape_all_details(pages, on_progress)
        else:
            return self._scrape_listing_only(pages, None, on_progress)

    # ─────────────────────────────────────────────────────────────────
    # Stratégie 1 : 2 phases (listing + détail uniquement si match date)
    # ─────────────────────────────────────────────────────────────────
    def _scrape_two_phase(self, pages, target_date, on_progress):
        """
        Phase 1 : collecte les URLs et dates depuis le listing (rapide).
        Phase 2 : visite uniquement les détails correspondant à la date cible.
        """
        # ── Phase 1 ──────────────────────────────────────────────────
        matched_listing = []   # [{url, date_raw, date_obj, ...}]
        stopped_early = False

        for page_num in range(1, pages + 1):
            if self._is_stopped:
                break

            page_url = f"{self.BASE_URL}?page={page_num}" if page_num > 1 else self.BASE_URL
            if on_progress:
                on_progress(
                    (page_num - 1) / pages * 0.4,
                    1,
                    f"[Phase 1] Scan listing page {page_num}/{pages}..."
                )

            try:
                resp = self._get(page_url)
                jobs_listing = parse_listing_page(resp.text)
            except Exception as e:
                if on_progress:
                    on_progress(page_num / pages * 0.4, 1, f"Erreur page {page_num}: {e}")
                continue

            if not jobs_listing:
                if on_progress:
                    on_progress(page_num / pages * 0.4, 1, "Plus d'offres sur le site.")
                break

            page_has_match = False
            all_older = True

            for job in jobs_listing:
                date_raw = job.get("date", "")
                pub_date = parse_french_date(date_raw)

                if pub_date is None:
                    # Date inconnue → inclure par prudence
                    job["_date_obj"] = None
                    matched_listing.append(job)
                    all_older = False
                    continue

                pub = pub_date.date()
                if pub == target_date:
                    job["_date_obj"] = pub
                    job["source"] = self.source_name
                    matched_listing.append(job)
                    page_has_match = True
                    all_older = False
                elif pub > target_date:
                    # Date plus récente → on continue (pas encore arrivé à la cible)
                    all_older = False
                # elif pub < target_date → date plus ancienne, on arrêtera si toute la page l'est

            # Si toute la page est plus ancienne que la cible → inutile de continuer
            if all_older:
                if on_progress:
                    on_progress(
                        page_num / pages * 0.4, 1,
                        f"Arret anticipé : toutes les offres de la page {page_num} "
                        f"sont anterieures au {target_date.strftime('%d/%m/%Y')}."
                    )
                stopped_early = True
                break

            time.sleep(self.delay)

        if on_progress:
            on_progress(
                0.4, 1,
                f"Phase 1 terminee : {len(matched_listing)} offres candidates "
                f"trouvees sur {pages} pages."
            )

        if not matched_listing:
            if on_progress:
                on_progress(1, 1, "Aucune offre pour cette date dans les pages scannees.")
            return []

        # ── Phase 2 ──────────────────────────────────────────────────
        all_jobs = []
        total = len(matched_listing)

        for i, listing_job in enumerate(matched_listing):
            if self._is_stopped:
                break

            url = listing_job.get("url")
            if not url:
                continue

            if on_progress:
                on_progress(
                    0.4 + (i / total) * 0.6, 1,
                    f"[Phase 2] Detail {i+1}/{total}: {listing_job.get('title', '')[:50]}"
                )

            try:
                resp = self._get(url)
                job = parse_detail_page(resp.text, url)
                
                # Verify date matches target_date
                detail_date_str = job.get("date")
                if target_date and detail_date_str:
                    parsed_det_date = self._parse_detail_date(detail_date_str)
                    if parsed_det_date and parsed_det_date != target_date:
                        # Skip if it definitely does not match target_date
                        continue

                # Fusionner les données du listing si le détail manque des infos
                for k in ("industry", "salary", "id"):
                    if not job.get(k) and listing_job.get(k):
                        job[k] = listing_job[k]
                job["source"] = self.source_name
                all_jobs.append(job)
            except Exception:
                # En cas d'erreur réseau, garder les données du listing
                listing_job["source"] = self.source_name
                all_jobs.append(listing_job)

            time.sleep(self.delay)

        status = "Interrompu" if self._is_stopped else "Termine"
        if on_progress:
            on_progress(1, 1, f"{status}: {len(all_jobs)} offres du {target_date.strftime('%d/%m/%Y')} trouvees.")

        return all_jobs

    # ─────────────────────────────────────────────────────────────────
    # Stratégie 2 : listing seul avec ou sans filtre date
    # ─────────────────────────────────────────────────────────────────
    def _scrape_listing_only(self, pages, target_date, on_progress):
        all_jobs = []
        total_checked = 0

        for page_num in range(1, pages + 1):
            if self._is_stopped:
                break

            page_url = f"{self.BASE_URL}?page={page_num}" if page_num > 1 else self.BASE_URL
            if on_progress:
                on_progress(page_num - 1, pages, f"Listing page {page_num}/{pages}...")

            try:
                resp = self._get(page_url)
                jobs = parse_listing_page(resp.text)
                for j in jobs: j["source"] = self.source_name
            except Exception as e:
                if on_progress:
                    on_progress(page_num, pages, f"Erreur page {page_num}: {e}")
                continue

            if not jobs:
                if on_progress:
                    on_progress(page_num, pages, "Plus d'offres.")
                break

            all_older = True
            for job in jobs:
                total_checked += 1
                if target_date:
                    pub_date = parse_french_date(job.get("date", ""))
                    if pub_date is None or pub_date.date() == target_date:
                        all_jobs.append(job)
                        all_older = False
                    elif pub_date.date() > target_date:
                        all_older = False
                else:
                    all_jobs.append(job)
                    all_older = False

            if target_date and all_older:
                if on_progress:
                    on_progress(page_num, pages, "Arret anticipé : dates trop anciennes.")
                break

            time.sleep(self.delay)

        status = "Interrompu" if self._is_stopped else "Termine"
        if on_progress:
            on_progress(pages, pages, f"{status}: {len(all_jobs)} offres sur {total_checked} verifiees.")

        return all_jobs

    # ─────────────────────────────────────────────────────────────────
    # Stratégie 3 : toutes pages en mode détail, sans filtre
    # ─────────────────────────────────────────────────────────────────
    def _scrape_all_details(self, pages, on_progress):
        all_jobs = []
        total_checked = 0

        for page_num in range(1, pages + 1):
            if self._is_stopped:
                break

            page_url = f"{self.BASE_URL}?page={page_num}" if page_num > 1 else self.BASE_URL
            if on_progress:
                on_progress(page_num - 1, pages, f"Recuperation page {page_num}/{pages}...")

            try:
                resp = self._get(page_url)
                soup = BeautifulSoup(resp.text, "html.parser")
                offer_urls = []
                for article in soup.find_all("article"):
                    link = article.select_one('h2 a[href*="/offres-emploi/"]')
                    if link:
                        href = link["href"]
                        full = f"https://www.keejob.com{href}" if href.startswith("/") else href
                        offer_urls.append(full)
            except Exception as e:
                if on_progress:
                    on_progress(page_num, pages, f"Erreur page {page_num}: {e}")
                continue

            if not offer_urls:
                if on_progress:
                    on_progress(page_num, pages, "Plus d'offres.")
                break

            for i, url in enumerate(offer_urls):
                if self._is_stopped:
                    break
                total_checked += 1
                if on_progress:
                    on_progress(
                        page_num - 1 + i / len(offer_urls), pages,
                        f"Scraping detail: {i+1}/{len(offer_urls)} (Offre #{total_checked})"
                    )
                try:
                    resp2 = self._get(url)
                    job = parse_detail_page(resp2.text, url)
                    job["source"] = self.source_name
                    all_jobs.append(job)
                except Exception:
                    continue
                time.sleep(self.delay)

            time.sleep(self.delay)

        status = "Interrompu" if self._is_stopped else "Termine"
        if on_progress:
            on_progress(pages, pages, f"{status}: {len(all_jobs)} offres recuperees.")

        return all_jobs
