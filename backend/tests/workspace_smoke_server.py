"""Isolated browser QA server: in-memory data, deterministic AI, no external calls."""
import os
os.environ['ENVIRONMENT'] = 'test'
os.environ['FRONTEND_BASE_URL'] = 'http://127.0.0.1:3101'
os.environ['JWT_SECRET_KEY'] = 'isolated-workspace-browser-test-only'
import json
import mongomock
import uvicorn
from app.main import app
from app.database import get_db
from app.database.mongo import _ensure_indexes
from app.services.ai import service as ai

db = mongomock.MongoClient()['workspace_browser_test']
_ensure_indexes(db)
app.dependency_overrides[get_db] = lambda: db
ai.is_configured = lambda: True

def complete(system, source, **kwargs):
    return json.dumps({
        'headline': 'Développeuse Python', 'professional_summary': 'Développeuse Python spécialisée dans les applications web.',
        'phone': '+216 20 123 456', 'city': 'Tunis',
        'experiences': [{'job_title': 'Développeuse', 'company': 'Entreprise de test', 'start_date': '2022-01-01',
                         'start_date_precision': 'year', 'is_current': True, 'missions': ['Développé des applications web en Python.']}],
        'education_entries': [{'degree': 'Master informatique', 'institution': 'Université de test', 'end_date': '2022-01-01', 'end_date_precision': 'year'}],
        'skills': [{'name': 'Python', 'category': 'langage'}, {'name': 'React', 'category': 'framework'}],
        'languages': [{'name': 'Français', 'level_scale': 'descriptive', 'level': 'courant'}],
    })
ai._complete = complete
if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=8101)
