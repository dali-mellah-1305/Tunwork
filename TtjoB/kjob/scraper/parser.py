import re
import unicodedata
from datetime import datetime, timedelta
from bs4 import BeautifulSoup

# Use ascii strings for dictionary keys to avoid encoding issues
MONTHS_FR = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
}

def clean_text(text: str) -> str:
    """Normalise les espaces et sauts de ligne."""
    if not text:
        return ""
    return " ".join(text.split())

def remove_accents(text: str) -> str:
    """Supprime les accents pour eviter les problemes d'encodage."""
    if not text:
        return ""
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    return text.lower()

def parse_french_date(date_str: str) -> datetime | None:
    """Convertit une date française en datetime."""
    if not date_str:
        return None

    date_str = clean_text(date_str).lower()
    date_str_no_accents = remove_accents(date_str)

    if "aujourd'hui" in date_str_no_accents:
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if "hier" in date_str_no_accents:
        return (datetime.now() - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

    # Match for: 23 avril 2026 or 23 aout 2026
    match = re.match(r"(\d{1,2})\s+([a-z]+)\s+(\d{4})", date_str_no_accents)
    if match:
        day, month_str, year = int(match.group(1)), match.group(2), int(match.group(3))
        month = MONTHS_FR.get(month_str)
        if month:
            return datetime(year, month, day)

    return None

def parse_listing_page(html: str, base_url: str = "https://www.keejob.com") -> list[dict]:
    """Parse le HTML d'une page de liste d'offres."""
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    articles = soup.find_all("article")

    for article in articles:
        job: dict = {}
        
        # --- Titre & URL ---
        title_link = article.select_one("h2 a")
        if title_link:
            job["title"] = clean_text(title_link.get_text())
            href = title_link.get("href", "")
            job["url"] = f"{base_url}{href}" if href.startswith("/") else href
            match = re.search(r"/offres-emploi/(\d+)/", href)
            job["id"] = match.group(1) if match else None

        # --- Entreprise ---
        company_link = article.select_one('p a[href*="/companies/"]')
        if company_link:
            job["company"] = clean_text(company_link.get_text())

        # --- Tags ---
        tag_spans = article.select("span.inline-flex.items-center")
        job["contract_type"] = None
        job["salary"] = None
        job["industry"] = None
        
        for tag in tag_spans:
            text = clean_text(tag.get_text())
            if not text: continue
            
            lowered = remove_accents(text)
            contract_keywords = ["cdi", "cdd", "sivp", "stage", "freelance", "interim", "saisonnier", "pfe"]
            if any(kw in lowered for kw in contract_keywords):
                job["contract_type"] = text
            elif "tnd" in lowered or ("-" in text and any(c.isdigit() for c in text)):
                job["salary"] = text
            else:
                job["industry"] = text

        # --- Date & Lieu ---
        info_divs = article.select("div.flex.items-center.whitespace-nowrap")
        job["date"] = None
        job["location"] = None
        for div in info_divs:
            text = clean_text(div.get_text())
            lowered = remove_accents(text)
            months = list(MONTHS_FR.keys())
            if any(m in lowered for m in months) or any(w in lowered for w in ["aujourd'hui", "hier"]):
                job["date"] = text
            else:
                job["location"] = text

        if job.get("title"):
            jobs.append(job)

    return jobs

def parse_detail_page(html: str, url: str) -> dict:
    """Parse le HTML de la page détail d'une offre."""
    soup = BeautifulSoup(html, "html.parser")
    job = {
        "url": url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    h1 = soup.find("h1")
    job["title"] = clean_text(h1.get_text()) if h1 else None

    import re
    cl = soup.select_one('a[href*="/companies/"]')
    company_name = clean_text(cl.get_text()) if cl else None
    
    if not company_name and job["title"] and " recrute " in job["title"].lower():
        parts = re.split(r'\s+recrute\s+', job["title"], flags=re.IGNORECASE)
        if len(parts) > 1 and len(parts[0].strip()) > 2:
            company_name = parts[0].strip()
            
    job["company"] = company_name if company_name else "Non précisé"

    mapping = {
        "Date de publication": "date",
        "Lieu de travail": "location",
        "Type de contrat": "contract_type",
        "Salaire proposé": "salary",
        "Expérience requise": "experience",
        "Niveau d'études": "education_level",
        "Référence": "reference",
        "Disponibilité": "availability",
        "Secteur d'activité": "industry"
    }

    for label, key in mapping.items():
        # Fallback pour eviter les soucis d'encodage lors de la recherche
        # On cherche par un mot cle si exact match rate
        elem = soup.find(string=lambda t: t and t.strip() == label)
        
        # Si non trouve, on tente un fallback (ex: pb d'accents sur le HTML)
        if not elem:
            # Fallback search by partial match 
            if key == "experience":
                elem = soup.find(string=lambda t: t and "rience requise" in t)
            elif key == "education_level":
                elem = soup.find(string=lambda t: t and "études" in t)
            elif key == "salary":
                elem = soup.find(string=lambda t: t and "Salaire" in t)
            elif key == "industry":
                elem = soup.find(string=lambda t: t and "Secteur" in t and "activit" in t)
            elif key == "availability":
                elem = soup.find(string=lambda t: t and "Disponibilit" in t)
            elif key == "reference":
                elem = soup.find(string=lambda t: t and "rence" in t)
                
        if elem and elem.parent:
            nxt = elem.parent.find_next_sibling()
            if nxt:
                job[key] = clean_text(nxt.get_text())

    desc_h2 = soup.find("h2", string=lambda t: t and "Description" in t)
    if desc_h2 and desc_h2.parent:
        container = desc_h2.parent.find_next_sibling()
        if container:
            parts = []
            for tag in container.find_all(["p", "li", "h3", "h4", "strong", "em"], recursive=True):
                txt = clean_text(tag.get_text())
                if txt: parts.append(txt)
            job["description_full"] = "\n".join(parts) if parts else clean_text(container.get_text())
        else:
            job["description_full"] = None
    else:
        job["description_full"] = None

    return job
