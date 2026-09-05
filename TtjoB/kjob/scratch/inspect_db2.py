import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8')

conn = sqlite3.connect("data/jobs.db")
conn.row_factory = sqlite3.Row
cursor = conn.cursor()
cursor.execute("SELECT industry, COUNT(*) as count FROM job GROUP BY industry ORDER BY count DESC")
industries = cursor.fetchall()

print("INDUSTRIES IN DB:")
for ind in industries:
    print(f" - {ind['industry']}: {ind['count']}")

cursor.execute("SELECT title FROM job LIMIT 100")
titles = [r['title'] for r in cursor.fetchall()]
print("\nSOME TITLES:")
for t in titles[:30]:
    print(f" - {t}")

conn.close()
