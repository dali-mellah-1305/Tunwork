import time
import requests
import random
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .base import BaseScraper
from .tunisietravail_parser import parse_french_date_tt, parse_listing_page_tt, parse_detail_page_tt

class TunisieTravailScraper(BaseScraper):
    BASE_URL = "https://www.tunisietravail.net"
    
    @property
    def source_name(self) -> str:
        return "TunisieTravail"

    def __init__(self, delay=1.0, timeout=30, max_retries=3):
        self.delay = delay
        self.timeout = timeout
        self._is_stopped = False

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })
        
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=1.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def stop(self):
        self._is_stopped = True

    def _get(self, url):
        time.sleep(self.delay + random.uniform(0, 0.3))
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        resp.encoding = "utf-8"
        return resp

    def _parse_target_date(self, date_filter: str):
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
        from .tunisietravail_parser import parse_french_date_tt
        p = parse_french_date_tt(date_str)
        if p.get("year") and p.get("month") and p.get("day"):
            try:
                return datetime(p["year"], p["month"], p["day"]).date()
            except Exception:
                pass
        return None

    def scrape(self, pages=3, date_filter=None, detail_mode=True, on_progress=None) -> list[dict]:
        self._is_stopped = False
        target_date = None
        
        if date_filter and date_filter.strip():
            target_date = self._parse_target_date(date_filter)
            if target_date is None:
                if on_progress: on_progress(0, 1, "Erreur: Format de date invalide.")
                return []
                
        all_jobs = []
        matched_listing = []
        
        # PHASE 1: LISTING
        for page_num in range(1, pages + 1):
            if self._is_stopped: break
            
            page_url = f"{self.BASE_URL}/page/{page_num}/" if page_num > 1 else f"{self.BASE_URL}/"
            if on_progress: on_progress((page_num - 1) / pages * 0.4, 1, f"[{self.source_name}] Scan listing page {page_num}/{pages}...")
            
            try:
                resp = self._get(page_url)
                jobs_listing = parse_listing_page_tt(resp.text, page_url, self.BASE_URL)
            except Exception as e:
                if on_progress: on_progress(page_num / pages * 0.4, 1, f"Erreur page {page_num}: {e}")
                continue
                
            if not jobs_listing: break
            
            all_older = True
            for job in jobs_listing:
                parsed_date = parse_french_date_tt(job.get("date_raw", ""))
                
                # Check date match if target_date provided
                if target_date:
                    is_match = True
                    if parsed_date["year"] is not None and parsed_date["year"] != target_date.year:
                        is_match = False
                        if parsed_date["year"] < target_date.year: continue
                    if parsed_date["month"] is not None and parsed_date["month"] != target_date.month:
                        is_match = False
                    if parsed_date["day"] is not None and parsed_date["day"] != target_date.day:
                        is_match = False
                        
                    if is_match:
                        matched_listing.append(job)
                        all_older = False
                    elif parsed_date["year"] is not None and parsed_date["year"] >= target_date.year:
                        all_older = False
                else:
                    matched_listing.append(job)
                    all_older = False
                    
            if target_date and all_older:
                if on_progress: on_progress(page_num / pages * 0.4, 1, f"[{self.source_name}] Arrêt anticipé : dates trop anciennes.")
                break
                
        # PHASE 2: DETAILS
        total = len(matched_listing)
        for i, listing_job in enumerate(matched_listing):
            if self._is_stopped: break
            
            url = listing_job.get("url")
            if not url: continue
            
            if on_progress:
                on_progress(0.4 + (i / total) * 0.6, 1, f"[{self.source_name}] Détail {i+1}/{total}...")
                
            if detail_mode:
                try:
                    resp = self._get(url)
                    job = parse_detail_page_tt(resp.text, url)
                    
                    # Double check date matches target_date
                    detail_date_str = job.get("date")
                    if target_date and detail_date_str:
                        parsed_det_date = self._parse_detail_date(detail_date_str)
                        if parsed_det_date and parsed_det_date != target_date:
                            # Skip if parsed date definitely does not match
                            continue
                            
                    job["source"] = self.source_name
                    # Merge with basic info
                    if not job.get("title"): job["title"] = listing_job.get("title")
                    all_jobs.append(job)
                except Exception:
                    listing_job["source"] = self.source_name
                    all_jobs.append(listing_job)
            else:
                listing_job["source"] = self.source_name
                all_jobs.append(listing_job)
                
        status = "Interrompu" if self._is_stopped else "Terminé"
        if on_progress: on_progress(1, 1, f"[{self.source_name}] {status}: {len(all_jobs)} offres trouvées.")
        
        return all_jobs
