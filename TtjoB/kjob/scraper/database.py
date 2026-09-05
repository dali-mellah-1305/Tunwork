import sqlite3
import os
import hashlib
from difflib import SequenceMatcher
import pandas as pd
from datetime import datetime

DB_PATH = os.path.join("data", "jobs.db")

def get_db_connection():
    """Crée une connexion à la base de données SQLite."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialise la table job si elle n'existe pas."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS job (
            id TEXT PRIMARY KEY,
            title TEXT,
            company TEXT,
            location TEXT,
            date TEXT,
            contract_type TEXT,
            salary TEXT,
            industry TEXT,
            experience TEXT,
            education_level TEXT,
            reference TEXT,
            availability TEXT,
            description_full TEXT,
            url TEXT,
            source TEXT,
            scraped_at TEXT
        )
    """)
    conn.commit()
    conn.close()

def generate_db_id(job: dict) -> str:
    """Génère un identifiant unique robuste pour l'offre d'emploi."""
    source = job.get("source") or "Unknown"
    job_id = job.get("id") or job.get("reference")
    if job_id:
        return f"{source}_{job_id}"
    
    # Si aucun ID/référence, on utilise un hash de l'URL
    url = job.get("url") or ""
    if url:
        return f"{source}_{hashlib.md5(url.encode('utf-8')).hexdigest()}"
    
    # En dernier recours, hash du titre et de l'entreprise
    title = job.get("title") or ""
    company = job.get("company") or ""
    combined = f"{title}_{company}"
    return f"{source}_{hashlib.md5(combined.encode('utf-8')).hexdigest()}"

def clean_job_dict(job: dict) -> dict:
    """Nettoie et standardise les champs de l'offre pour la base de données."""
    cleaned = {}
    fields = [
        "title", "company", "location", "date", "contract_type",
        "salary", "industry", "experience", "education_level",
        "reference", "availability", "description_full", "url", "source"
    ]
    for field in fields:
        val = job.get(field)
        if val is None or (isinstance(val, float) and pd.isna(val)):
            cleaned[field] = ""
        else:
            cleaned[field] = str(val).strip()
            
    cleaned["scraped_at"] = job.get("scraped_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cleaned["id"] = generate_db_id(job)
    return cleaned

def check_similarity(str1: str, str2: str) -> float:
    """Calcule le ratio de similarité de Levenshtein entre deux chaînes."""
    if not str1 or not str2:
        return 0.0
    return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()

def is_duplicate(new_job: dict, existing_jobs: list[dict]) -> tuple[bool, str]:
    """
    Vérifie si une offre est déjà présente dans la liste existante.
    Retourne (is_duplicate, raison).
    """
    # 1. Vérification par identifiant unique généré
    new_id = new_job["id"]
    new_url = new_job.get("url", "")
    new_ref = new_job.get("reference", "")
    
    for exist in existing_jobs:
        exist_id = exist.get("id")
        exist_url = exist.get("url", "")
        exist_ref = exist.get("reference", "")
        
        # Correspondance exacte d'identifiants
        if exist_id == new_id:
            return True, f"ID identique ({new_id})"
        if new_url and exist_url == new_url:
            return True, f"URL identique ({new_url})"
        if new_ref and exist_ref == new_ref and new_ref != "":
            return True, f"Référence identique ({new_ref})"
            
        # 2. Vérification par similarité >= 90% sur le Titre + Entreprise
        title1 = new_job.get("title", "")
        title2 = exist.get("title", "")
        comp1 = new_job.get("company", "")
        comp2 = exist.get("company", "")
        
        # On compare la combinaison Titre + Entreprise
        comb1 = f"{title1} {comp1}"
        comb2 = f"{title2} {comp2}"
        
        sim_ratio = check_similarity(comb1, comb2)
        if sim_ratio >= 0.9:
            return True, f"Similarité titre/entreprise de {sim_ratio:.1%} (>= 90%) avec l'offre '{title2}' ({comp2})"
            
        # 3. Optionnel: Similarité de description s'il y a un fort doute
        # On vérifie si la description est très similaire (sur le début de la description)
        desc1 = new_job.get("description_full", "")
        desc2 = exist.get("description_full", "")
        if len(desc1) > 200 and len(desc2) > 200:
            desc_sim = check_similarity(desc1[:500], desc2[:500])
            if desc_sim >= 0.9:
                return True, f"Similarité de description de {desc_sim:.1%} (>= 90%)"
                
    return False, ""

def save_jobs(jobs: list[dict]) -> tuple[int, int, list[str]]:
    """
    Sauvegarde une liste d'offres dans la base de données.
    Élimine les doublons avant l'insertion.
    Retourne (nombre_insérés, nombre_doublons, logs_doublons).
    """
    init_db()
    
    # Charger les offres existantes pour la comparaison
    existing_jobs = load_all_jobs_dict()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    inserted_count = 0
    duplicate_count = 0
    logs = []
    
    for job in jobs:
        cleaned = clean_job_dict(job)
        
        # Vérifier les doublons
        dup, reason = is_duplicate(cleaned, existing_jobs)
        if dup:
            duplicate_count += 1
            logs.append(f"Doublon ignoré : {cleaned['title']} ({cleaned['company']}) - Raison: {reason}")
            continue
            
        # Insérer
        cursor.execute("""
            INSERT OR REPLACE INTO job (
                id, title, company, location, date, contract_type,
                salary, industry, experience, education_level,
                reference, availability, description_full, url,
                source, scraped_at
            ) VALUES (
                :id, :title, :company, :location, :date, :contract_type,
                :salary, :industry, :experience, :education_level,
                :reference, :availability, :description_full, :url,
                :source, :scraped_at
            )
        """, cleaned)
        
        # Ajouter à la liste existante en mémoire pour éviter les doublons dans le même batch
        existing_jobs.append(cleaned)
        inserted_count += 1
        
    conn.commit()
    conn.close()
    
    return inserted_count, duplicate_count, logs

def load_all_jobs_dict() -> list[dict]:
    """Charge toutes les offres sous forme de liste de dictionnaires."""
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM job")
    rows = cursor.fetchall()
    conn.close()
    
    jobs = []
    for row in rows:
        jobs.append(dict(row))
    return jobs

def load_all_jobs_df() -> pd.DataFrame:
    """Charge toutes les offres sous forme de DataFrame Pandas."""
    init_db()
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM job", conn)
    conn.close()
    return df
