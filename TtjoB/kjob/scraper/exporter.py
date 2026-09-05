import csv
import json
import pandas as pd

def to_dataframe(jobs: list[dict]) -> pd.DataFrame:
    """Convertit la liste de dictionnaires en DataFrame Pandas."""
    if not jobs:
        return pd.DataFrame()
    
    df = pd.DataFrame(jobs)
    # Assurer un ordre logique des colonnes s'il y a des données
    cols_order = [
        "title", "company", "date", "contract_type", "location", 
        "salary", "industry", "experience", "education_level", 
        "reference", "availability", "description_full", "url"
    ]
    # Ne garder que les colonnes qui existent
    cols = [c for c in cols_order if c in df.columns]
    # Ajouter les colonnes restantes
    cols.extend([c for c in df.columns if c not in cols])
    
    return df[cols]

def to_csv(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format CSV."""
    if not jobs:
        return
    
    df = to_dataframe(jobs)
    df.to_csv(filepath, index=False, encoding="utf-8-sig")

def to_json(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format JSON."""
    if not jobs:
        return
        
    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(jobs, fh, indent=2, ensure_ascii=False)

def to_excel(jobs: list[dict], filepath: str) -> None:
    """Sauvegarde au format Excel avec openpyxl."""
    if not jobs:
        return
        
    df = to_dataframe(jobs)
    # Remplacer les timezone pour éviter les erreurs Excel si datetime existant
    df.to_excel(filepath, index=False, engine='openpyxl')
