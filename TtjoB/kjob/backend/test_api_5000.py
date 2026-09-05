import sys
import os

# Add backend to python path
backend_path = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_path)

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

print("\n--- Testing /api/jobs?per_page=5000 ---")
r = client.get("/api/jobs?per_page=5000")
print("Status:", r.status_code)
print("Response:", r.text)
