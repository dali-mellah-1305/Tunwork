import sqlite3
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from scraper.mailer import is_it_offer, IT_KEYWORDS

conn = sqlite3.connect("data/jobs.db")
conn.row_factory = sqlite3.Row
cursor = conn.cursor()
cursor.execute("SELECT title, company, industry, description_full, source FROM job")
rows = cursor.fetchall()
conn.close()

print(f"Total jobs in database: {len(rows)}")
print("=" * 80)
it_count = 0

for row in rows:
    job = dict(row)
    
    # Let's see which keyword matches
    fields = [
        job.get("title", "") or "",
        job.get("industry", "") or "",
        job.get("description_full", "") or "",
    ]
    combined = " ".join(fields).lower()
    
    matching_kws = [kw for kw in IT_KEYWORDS if kw in combined]
    
    if matching_kws:
        it_count += 1
        print(f"[{job['source']}] Title: {job['title']} | Industry: {job['industry']}")
        print(f"  Matching keywords: {matching_kws}")
        print("-" * 50)
print(f"Total flagged as IT: {it_count}")
