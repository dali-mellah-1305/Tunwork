import sys
import os

# Add backend to python path
backend_path = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_path)

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

print("--- Testing /health ---")
r = client.get("/health")
print("Status:", r.status_code)
print("Response:", r.text)

print("\n--- Testing /api/jobs/metadata ---")
r = client.get("/api/jobs/metadata")
print("Status:", r.status_code)
print("Response:", r.text)

print("\n--- Testing /api/jobs ---")
r = client.get("/api/jobs")
print("Status:", r.status_code)
if r.status_code != 200:
    print("Response:", r.text)
else:
    print("Jobs retrieved:", len(r.json().get("jobs", [])))

print("\n--- Testing /api/scraping/status ---")
r = client.get("/api/scraping/status")
print("Status:", r.status_code)
print("Response:", r.text)
