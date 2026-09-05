import requests
import json

base_url = "http://localhost:8000"

print("1. Querying /health ...")
try:
    r = requests.get(f"{base_url}/health")
    print("Status:", r.status_code)
    print("Response:", r.text)
except Exception as e:
    print("Failed /health:", e)

print("\n2. Querying /api/jobs ...")
try:
    r = requests.get(f"{base_url}/api/jobs")
    print("Status:", r.status_code)
    print("Jobs retrieved count:", len(r.json().get("jobs", [])))
except Exception as e:
    print("Failed /api/jobs:", e)

print("\n3. Querying /api/jobs?per_page=5000 ...")
try:
    r = requests.get(f"{base_url}/api/jobs?per_page=5000")
    print("Status:", r.status_code)
    try:
        data = r.json()
        print("Response Keys:", list(data.keys()))
        print("Jobs count in response:", len(data.get("jobs", [])))
    except Exception:
        print("Response Text:", r.text[:200])
except Exception as e:
    print("Failed /api/jobs?per_page=5000:", e)

print("\n4. Querying /api/jobs/metadata ...")
try:
    r = requests.get(f"{base_url}/api/jobs/metadata")
    print("Status:", r.status_code)
    print("Response Keys:", list(r.json().keys()))
except Exception as e:
    print("Failed /api/jobs/metadata:", e)
