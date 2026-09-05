import re
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import urljoin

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

def parse_french_date_tt(date_text: str) -> dict:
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
        if token.isdigit() and len(token) == 4:
            result["year"] = int(token)
        elif token.isdigit() and 1 <= int(token) <= 31:
            result["day"] = int(token)
        else:
            for abbr, num in FRENCH_MONTHS.items():
                if token.startswith(abbr):
                    result["month"] = num
                    break
    
    return result

def parse_listing_page_tt(html: str, page_url: str, base_url: str = "https://www.tunisietravail.net") -> list[dict]:
    """Extrait les cartes d'offres depuis le HTML de la page de liste."""
    soup = BeautifulSoup(html, "html.parser")
    cards = []
    
    # Trouver les cartes
    articles = soup.find_all("article")
    if articles:
        cards.extend(articles)
    if not cards:
        for cls_pattern in [r"post", r"job", r"entry", r"offer", r"card", r"article"]:
            divs = soup.find_all("div", class_=re.compile(cls_pattern, re.I))
            cards.extend(divs)
    if not cards:
        seen = set()
        for link in soup.find_all("a", href=re.compile(r"tunisietravail\.net/[^/]+-\d+/?$")):
            parent = link.find_parent(["div", "article", "li", "section"])
            if parent and id(parent) not in seen:
                seen.add(id(parent))
                cards.append(parent)
                
    jobs = []
    seen_urls = set()
    for card in cards:
        link_tag = card.find("a", href=re.compile(r"tunisietravail\.net"))
        if not link_tag: continue
        
        url = link_tag.get("href", "").strip()
        if not url or url == page_url:
            url = urljoin(base_url, url)
            
        if url in seen_urls or re.search(r"/category/|/page/|/recruiter/|/users/|/contact", url):
            continue
            
        seen_urls.add(url)
        
        title = link_tag.get_text(strip=True)
        date_tag = card.find("span", class_=re.compile(r"date|time|badge", re.I))
        date_text = date_tag.get_text(strip=True) if date_tag else ""
        
        if not date_text:
            full_text = card.get_text(" ", strip=True)
            date_patterns = [
                r"\b(Jan|Fév|Fev|Mar|Avr|Mai|Juin|Juil|Août|Aout|Sept|Oct|Nov|Déc|Dec)[\.\w]*\s*,?\s*\d{4}\b",
                r"\b\d{1,2}\s+(Jan|Fév|Fev|Mar|Avr|Mai|Juin|Juil|Août|Aout|Sept|Oct|Nov|Déc|Dec)[\.\w]*\s*\d{4}\b",
            ]
            for pattern in date_patterns:
                match = re.search(pattern, full_text, re.IGNORECASE)
                if match:
                    date_text = match.group(0)
                    break
                    
        jobs.append({
            "url": url,
            "title": title,
            "date_raw": date_text
        })
        
    return jobs

def parse_detail_page_tt(html: str, url: str) -> dict:
    """Extrait toutes les informations détaillées d'une offre."""
    soup = BeautifulSoup(html, "html.parser")
    
    title = ""
    h1 = soup.find("h1")
    if h1: title = h1.get_text(strip=True)
    
    categories = []
    cat_container = soup.find("div", class_=re.compile(r"entry-meta|meta|tags", re.I))
    if cat_container:
        for cat_link in cat_container.find_all("a"):
            cat_text = cat_link.get_text(strip=True)
            if cat_text and cat_text not in categories:
                categories.append(cat_text)
                
    article = soup.find("article") or soup.find("div", class_=re.compile(r"content|entry", re.I))
    if article:
        for link in article.find_all("a", href=re.compile(r"/category/")):
            cat_text = link.get_text(strip=True)
            if cat_text and cat_text not in categories and len(cat_text) < 50:
                categories.append(cat_text)
                
    content_text = article.get_text("\n", strip=True) if article else soup.get_text("\n", strip=True)
    
    company = "Non précisé"
    
    # 1. Essayer d'extraire depuis le titre
    if title and " recrute " in title.lower():
        parts = re.split(r'\s+recrute\s+', title, flags=re.IGNORECASE)
        if len(parts) > 1 and len(parts[0].strip()) > 2:
            company = parts[0].strip()
            
    # 2. Fallback dans la description
    if company == "Non précisé":
        company_match = re.search(r"(?:Notre Entreprise|Entreprise)\s*:?\s*\n?\s*([A-Z][A-Za-z0-9\s&.'-]+)", content_text)
        if company_match:
            company = company_match.group(1).strip()
        else:
            lines = [l.strip() for l in content_text.split("\n") if l.strip()]
            for i, line in enumerate(lines[:10]):
                if " recrute " in line.lower() and len(line) > 10:
                    parts = re.split(r'\s+recrute\s+', line, flags=re.IGNORECASE)
                    if len(parts) > 1 and len(parts[0].strip()) > 2:
                        company = parts[0].strip().rstrip(",").title()
                        break
                    
    location = "Non précisé"
    for pattern in [r"Ville\s*[›>]\s*([A-Za-zÀ-ÿ0-9\s,.'-]+)", r"Lieu\s*[›:]\s*([A-Za-zÀ-ÿ0-9\s,.'-]+)", r"Localisation\s*[›:]\s*([A-Za-zÀ-ÿ0-9\s,.'-]+)"]:
        loc_match = re.search(pattern, content_text, re.IGNORECASE)
        if loc_match:
            location = loc_match.group(1).strip().rstrip("Tel").rstrip("/").strip()
            break
            
    description = ""
    if article:
        for unwanted in article.find_all(["div", "section"], class_=re.compile(r"sidebar|related|share|comment|footer|navigation|pagination", re.I)):
            unwanted.decompose()
        description = article.get_text("\n", strip=True)
        lines = [l for l in description.split("\n") if l.strip()]
        description = "\n".join(lines)
    if not description:
        description = content_text
        
    exact_date = ""
    meta_date = soup.find("meta", property="article:published_time")
    if meta_date and meta_date.get("content"):
        try:
            dt = datetime.fromisoformat(meta_date["content"].replace("Z", "+00:00"))
            exact_date = dt.strftime("%d/%m/%Y")
        except Exception:
            pass
    if not exact_date:
        for pattern in [r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", r"\b(\d{1,2})\s+(Jan|Fév|Fev|Mar|Avr|Mai|Juin|Juil|Août|Aout|Sept|Oct|Nov|Déc|Dec)[a-z]*\s+(\d{4})\b"]:
            dmatch = re.search(pattern, content_text, re.IGNORECASE)
            if dmatch:
                exact_date = dmatch.group(0)
                break
                
    reference = ""
    ref_match = re.search(r"-(\d+)/?$", url)
    if ref_match: reference = ref_match.group(1)
    
    contract_type = "Non précisé"
    # Basic contract detection
    lowered_desc = description.lower()
    for ct in ["cdi", "cdd", "sivp", "freelance", "stage"]:
        if re.search(rf"\b{ct}\b", lowered_desc):
            contract_type = ct.upper()
            break
            
    salary = ""
    salary_match = re.search(r"(?:salaire|rémunération).*?(\d+[\s\d]*[a-zA-Z€$]*)", lowered_desc, re.IGNORECASE)
    if salary_match:
        salary = salary_match.group(1).strip()
    
    return {
        "url": url,
        "title": title,
        "company": company,
        "location": location,
        "date": exact_date,
        "reference": reference,
        "contract_type": contract_type,
        "salary": salary,
        "industry": ", ".join(categories[:2]) if categories else "Non précisé",
        "description_full": description,
    }
