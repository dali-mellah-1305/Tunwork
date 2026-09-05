import sqlite3, os
db = r'D:\QuickHire\TtjoB\kjob\data\jobs.db'
print("DB PATH:", db)
print("DB EXISTS:", os.path.exists(db))
con = sqlite3.connect(db)
cur = con.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
print("Tables:", cur.fetchall())
try:
    cur.execute("SELECT COUNT(*) FROM job")
    print("Job count:", cur.fetchone())
except Exception as e:
    print("Error:", e)
con.close()
