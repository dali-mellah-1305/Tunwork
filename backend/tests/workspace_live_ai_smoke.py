"""Opt-in provider smoke: synthetic data only, uses server environment credentials."""
import os
os.environ['ENVIRONMENT'] = 'test'
import json
import sys
import mongomock
from app.services import cv_service, cv_workspace_service
from app.services.ai import service as ai
from app.schemas.cv import CvCreate, CvUpdate
from app.schemas.cv_workspace import WorkspaceGenerate

if __name__ == '__main__':
    if not ai.is_configured():
        raise SystemExit('NOT_CONFIGURED: no server-side AI provider is available.')
    db = mongomock.MongoClient()['workspace_live_ai_smoke']
    cv = cv_service.create_cv(db, 1, CvCreate())
    cv = cv_service.update_cv(db, cv, CvUpdate(first_name='Camille', last_name='Test', email='camille@example.com'))
    try:
        prompt = ('Expérience : développeuse chez Entreprise Test depuis 2022, développement avec Laravel.\n'
                  'Compétences : Python.\nFormation : Master informatique en 2022 à Université Test.') if '--laravel' in sys.argv else (
                  'Profil fictif de test : développeuse Python chez Entreprise Test depuis 2022, Master informatique à Université Test en 2022. Compétences : Python et React. Français courant. Objectif : développeuse web.')
        result = cv_workspace_service.generate(cv, WorkspaceGenerate(
            prompt=prompt,
            tone='professional', language='fr'))
        content = result.model_dump(mode='json', exclude_unset=True)
        assert content.get('professional_summary') or content.get('experiences')
        if '--laravel' in sys.argv:
            assert any('laravel' in [t.casefold() for t in e.get('technologies', [])]
                       for e in content.get('experiences', [])), 'Laravel missing from experience technologies'
            assert all('laravel' not in s['name'].casefold() for s in content.get('skills', [])), 'Laravel promoted to global skills'
            assert any('python' in s['name'].casefold() for s in content.get('skills', [])), 'Explicit Python skill missing'
        print('PASS: real provider returned schema-valid content. Fields:', ', '.join(content.keys()))
    except Exception as exc:
        print('FAILED:', type(exc).__name__)
        # Local application errors only, never provider response bodies/prompts.
        if type(exc) is ai.AIServiceUnavailableError and exc.__cause__ is None:
            print('Application reason:', str(exc))
        cause = exc.__cause__
        if isinstance(cause, (TypeError, ValueError)):
            print('Validation cause:', type(cause).__name__)
            if hasattr(cause, 'errors'):
                print('Invalid fields:', [(e['loc'], e['type']) for e in cause.errors(
                    include_input=False, include_context=False)])
        raise SystemExit(1)
