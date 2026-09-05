import sqlite3
import re
import sys
import unicodedata

sys.stdout.reconfigure(encoding='utf-8')

def is_it_offer(job: dict) -> bool:
    def normalize(text: str) -> str:
        if not text:
            return ""
        text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
        return text.lower()

    title = normalize(job.get("title", ""))
    industry = normalize(job.get("industry", ""))
    desc = normalize(job.get("description_full", ""))
    
    # 1. Industry check
    if any(kw in industry for kw in ["informatique", "telecom"]):
        return True
        
    non_it_industries = [
        "sante", "paramedical", "optique", "agriculture", "agro-alimentaire",
        "environnement", "recrutement", "ressources humaines", "commerce", "vente",
        "distribution", "architecture", "immobilier", "btp", "tourisme", "hotellerie",
        "restauration", "loisirs", "cosmetique", "parfumerie", "luxe", "comptabilite",
        "chimie", "biologie", "physique", "transport", "logistique", "automobile",
        "moteurs", "mecaniques", "textile", "habillement", "juridique", "droit"
    ]
    is_non_it_industry = any(ind in industry for ind in non_it_industries)
    
    title_words = set(re.findall(r'\b\w+\b', title))
    
    it_terms = [
        "developpeur", "developer", "dev", "informatique", "informaticien", "informaticienne",
        "logiciel", "software", "devops", "sysadmin", "system administrator", "cloud",
        "aws", "azure", "docker", "kubernetes", "cybersecurite", "securite informatique",
        "data scientist", "data engineer", "data analyst", "database admin",
        "administrateur systeme", "administrateur reseau", "administrateur reseaux",
        "admin systeme", "admin reseau", "admin reseaux", "architecte logiciel",
        "architecte cloud", "architecte it", "architecte systeme", "product owner",
        "scrum master", "qa engineer", "helpdesk", "help desk", "webmaster",
        "web designer", "webdesigner", "integrateur web", "consultant bi",
        "business intelligence", "power bi", "flutter", "kotlin", "swift",
        "symfony", "laravel", "prestashop", "react", "angular", "nodejs",
        "fullstack", "full stack", "frontend", "backend", "it"
    ]
    
    tech_terms = [
        "python", "java", "javascript", "php", "c++", "c#", "dotnet", "sql", "oracle", "mysql", "postgresql", "mongodb", "sap", "erp"
    ]
    
    def matches_any_term(terms, words_set, text):
        for term in terms:
            if " " in term:
                if term in text:
                    return True
            else:
                if term in words_set:
                    return True
        return False
        
    has_it_term = matches_any_term(it_terms, title_words, title)
    has_tech_term = matches_any_term(tech_terms, title_words, title)
    
    is_it_role = False
    
    it_adj = [
        "informatique", "logiciel", "software", "systemes", "reseaux", "telecom",
        "devops", "cloud", "data", "qa", "test", "decisionnel", "it", "web",
        "developpement", "bi", "secops"
    ]
    
    has_engineer = any(w in title_words for w in ["ingenieur", "ingenieure", "engineer"])
    has_technician = any(w in title_words for w in ["technicien", "technicienne", "technician"])
    has_manager = "chef de projet" in title or "project manager" in title or "consultant" in title
    has_stage = any(w in title_words for w in ["stage", "pfe", "stagiaire"])
    
    if has_engineer or has_technician or has_manager or has_stage:
        has_it_adj = any(adj in title_words for adj in it_adj) or any(adj in title for adj in it_adj if " " in adj)
        if has_it_adj or "informatique" in industry:
            is_it_role = True

    is_support = "helpdesk" in title_words or "help desk" in title or "support technique" in title or "support informatique" in title
    
    is_it = has_it_term or has_tech_term or is_it_role or is_support
    
    if is_it:
        if is_non_it_industry:
            strong_it = ["developpeur", "developer", "dev", "sysadmin", "system administrator", "administrateur systeme", "database", "architecte logiciel"]
            has_strong = any(w in title_words for w in strong_it) or any(w in title for w in strong_it if " " in w)
            if not has_strong:
                return False
                
        exclusion_words = [
            "civil", "mecanique", "electrique", "electronique", "agronome", "vente",
            "commercial", "comptable", "finance", "marketing", "ressources humaines",
            "rh", "production", "maintenance", "chimie", "biologie", "infirmier",
            "medecin", "pharmacien", "gardien", "chauffeur", "coursier", "couturiere",
            "machiniste", "aide", "patissier", "patissiere", "cuisinier", "serveur",
            "achat", "logistique", "textile", "habillement"
        ]
        
        has_exclusion = False
        for ex in exclusion_words:
            if " " in ex:
                if ex in title:
                    has_exclusion = True
                    break
            else:
                if ex in title_words:
                    has_exclusion = True
                    break
                    
        if has_exclusion:
            strong_override = ["developpeur", "developer", "logiciel", "software"]
            if not any(w in title_words for w in strong_override):
                return False
                
        return True
        
    return False

conn = sqlite3.connect("data/jobs.db")
conn.row_factory = sqlite3.Row
cursor = conn.cursor()
cursor.execute("SELECT title, company, industry, description_full, source FROM job")
rows = cursor.fetchall()
conn.close()

it_jobs = []
non_it_jobs = []

for row in rows:
    job = dict(row)
    if is_it_offer(job):
        it_jobs.append(job)
    else:
        non_it_jobs.append(job)

print(f"Total jobs: {len(rows)}")
print(f"Flagged as IT: {len(it_jobs)}")
print(f"Flagged as NON-IT: {len(non_it_jobs)}")
print("=" * 80)
print("SAMPLES OF FLAGGED IT JOBS:")
for j in it_jobs:
    print(f" - [{j['source']}] Title: {j['title']} | Industry: {j['industry']}")
