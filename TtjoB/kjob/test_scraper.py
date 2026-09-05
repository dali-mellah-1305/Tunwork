from scraper.core import KeejobScraper
from datetime import datetime

# Test 1: sans filtre de date (mode listing rapide)
s = KeejobScraper(delay=0.1)
jobs = s.scrape(pages=1, detail_mode=False)
print(f"Test 1 - Sans filtre listing: {len(jobs)} offres")

# Test 2: avec date d'aujourd'hui + mode detail
today = datetime.now().strftime("%d/%m/%Y")
s2 = KeejobScraper(delay=0.1)
logs = []
def cb(c, t, m): 
    logs.append(m)
    print(" ", m)
jobs2 = s2.scrape(pages=2, date_filter=today, detail_mode=True, on_progress=cb)
print(f"\nTest 2 - Filtre {today}: {len(jobs2)} offres")
if jobs2:
    j = jobs2[0]
    print(f"  Titre: {j.get('title')}")
    print(f"  Date: {j.get('date')}")
    print(f"  Description: {str(j.get('description_full',''))[:80]}")
