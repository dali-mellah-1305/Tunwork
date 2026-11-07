import json
import pytest
from app.services.ai import service as ai
from app.schemas.cv_workspace import WorkspaceContent
from .test_cv import _register_and_login, SECOND_USER_PAYLOAD


def create(client, valid_payload):
    _register_and_login(client, valid_payload)
    return client.post('/api/cv', json={}).json()


def test_profile_prefill(client, valid_payload):
    cv = create(client, valid_payload)
    assert cv['first_name'] == 'Camille'
    assert cv['last_name'] == 'Moreau'
    assert cv['email'] == valid_payload['email']


def test_compose_review_apply_undo_and_conflict(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    calls = []
    def complete(system, source, **kwargs):
        calls.append(json.loads(source))
        return json.dumps({'headline': 'Ingénieure', 'professional_summary': 'Développement Python.',
                           'skills': [{'name': 'Python', 'category': 'langage'}]})
    monkeypatch.setattr(ai, '_complete', complete)
    response = client.post(f"/api/cv/{cv['id']}/compose", json={'prompt': 'Je développe en Python.', 'tone': 'concise'})
    assert response.status_code == 200, response.text
    proposal = response.json()
    assert calls[0]['cv']['email'] == valid_payload['email']
    assert calls[0]['tone'] == 'concise'
    assert client.get(f"/api/cv/{cv['id']}").json()['headline'] is None
    result = client.put(f"/api/cv/{cv['id']}/content", json=proposal)
    assert result.status_code == 200, result.text
    assert result.json()['skills'][0]['name'] == 'Python'
    assert result.json()['email'] == valid_payload['email']
    assert client.put(f"/api/cv/{cv['id']}/content", json=proposal).status_code == 409
    undone = client.post(f"/api/cv/{cv['id']}/undo", json={})
    assert undone.status_code == 200, undone.text
    assert undone.json()['headline'] is None
    assert client.post(f"/api/cv/{cv['id']}/redo", json={}).json()['headline'] == 'Ingénieure'


def test_ownership_every_workspace_operation(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)
    for method, path, payload in [
        ('post', 'compose', {'prompt': 'Un parcours professionnel'}),
        ('post', 'import-json', {'text': '{}'}),
        ('put', 'content', {'expected_updated_at': cv['updated_at'], 'content': {'headline': 'Volé'}}),
    ]:
        assert getattr(client, method)(f"/api/cv/{cv['id']}/{path}", json=payload).status_code == 404


def test_cavi_json_complete_mapping_and_roundtrip(client, valid_payload):
    cv = create(client, valid_payload)
    cavi = {'title': 'CV Cavi', 'personalInfo': {'fullName': 'Nadia Test', 'jobTitle': 'Dev', 'linkedin': 'linkedin.com/in/test'},
            'experiences': [{'role': 'Dev', 'company': 'Entreprise', 'startDate': '2020', 'endDate': 'Présent', 'current': True, 'bullets': ['Développé une application.']}],
            'education': [{'degree': 'Master', 'institution': 'Université', 'startDate': '2018', 'endDate': '2020'}],
            'skillCategories': [{'categoryName': 'Techniques', 'skills': [{'name': 'Python', 'level': 'Avancé'}]}],
            'languages': [{'language': 'Anglais', 'proficiency': 'Professionnel / B2'}],
            'certifications': [{'name': 'Certification', 'date': '2023'}],
            'projects': [{'title': 'Projet', 'description': 'Description', 'technologies': ['Python']}],
            'interests': [{'name': 'Sport', 'details': 'Course'}],
            'customSections': [{'title': 'Publications', 'items': [{'title': 'Article', 'date': '2024', 'description': 'Texte'}]}],
            'theme': {'template': 'nordic', 'primaryColor': '#334155', 'visibleSections': {'interests': False}}}
    response = client.post(f"/api/cv/{cv['id']}/import-json", json={'text': json.dumps(cavi)})
    assert response.status_code == 200, response.text
    result = client.put(f"/api/cv/{cv['id']}/content", json=response.json())
    assert result.status_code == 200, result.text
    saved = result.json()
    assert saved['template_id'] == 'cavi_nordic'
    assert saved['experiences'][0]['start_date_precision'] == 'year'
    assert saved['languages'][0]['level'] == 'B2'
    assert saved['custom_sections'][1]['is_visible'] is False
    backup = {'format': 'tunwork-cv-v1', 'content': saved}
    imported = client.post(f"/api/cv/{cv['id']}/import-json", json={'text': json.dumps(backup)})
    assert imported.status_code == 200, imported.text
    assert imported.json()['content']['projects'][0]['name'] == 'Projet'


@pytest.mark.parametrize('content', [{'experiences': None}, {'design_settings': None}, {'name': None}, {'website_url': 'javascript:alert(1)'}])
def test_invalid_content_never_writes(client, valid_payload, content):
    cv = create(client, valid_payload)
    result = client.put(f"/api/cv/{cv['id']}/content", json={'expected_updated_at': cv['updated_at'], 'content': content})
    assert result.status_code == 422
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_partial_content_does_not_clear_links():
    assert WorkspaceContent(headline='Dev').model_dump(exclude_unset=True) == {'headline': 'Dev'}


def test_unavailable_ai_never_fabricates_cv(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    monkeypatch.setattr(ai, '_complete', lambda *args, **kwargs: '{}')
    result = client.post(f"/api/cv/{cv['id']}/compose", json={'prompt': 'Je développe en Python.'})
    assert result.status_code == 503
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_compose_repairs_invalid_schema_before_returning_proposal(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    responses = iter([{'skills': None, 'headline': 'Dev'},
                      {'headline': 'Dev', 'skills': [{'name': 'Python', 'category': 'langage'}]}])
    calls = []
    def complete(system, source, **kwargs):
        calls.append(system)
        return json.dumps(next(responses))
    monkeypatch.setattr(ai, '_complete', complete)
    response = client.post(f"/api/cv/{cv['id']}/compose", json={'prompt': 'Compétences : Python.'})
    assert response.status_code == 200, response.text
    assert len(calls) == 2
    assert 'skills' in calls[1]
    assert response.json()['content']['skills'][0]['name'] == 'Python'
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_compose_stops_after_one_schema_repair(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    calls = []
    def complete(*args, **kwargs):
        calls.append(1)
        return json.dumps({'skills': None})
    monkeypatch.setattr(ai, '_complete', complete)
    response = client.post(f"/api/cv/{cv['id']}/compose", json={'prompt': 'Compétences : Python.'})
    assert response.status_code == 503
    assert len(calls) == 2
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_compose_accepts_dates_in_generated_sections(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    monkeypatch.setattr(ai, '_complete', lambda *args, **kwargs: json.dumps({
        'experiences': [{'job_title': 'Dev', 'company': 'Test',
                         'start_date': '2022-01-01', 'start_date_precision': 'year',
                         'is_current': True, 'technologies': ['Laravel']}],
        'education_entries': [{'degree': 'Master', 'institution': 'Université Test',
                               'end_date': '2022-06-01', 'end_date_precision': 'month'}],
        'skills': [{'name': 'Python', 'category': 'langage'}]}))
    response = client.post(f"/api/cv/{cv['id']}/compose", json={
        'prompt': 'Expérience : Dev Laravel chez Test depuis 2022. Compétences : Python.'})
    assert response.status_code == 200, response.text
    assert response.json()['content']['experiences'][0]['start_date'] == '2022-01-01'
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_embedded_photo_roundtrip_and_undo(client, valid_payload, monkeypatch, tmp_path):
    import io
    import base64
    from PIL import Image
    from app.core.config import settings
    monkeypatch.setattr(settings, 'UPLOAD_DIR', str(tmp_path))
    cv = create(client, valid_payload)
    buffer = io.BytesIO()
    Image.new('RGB', (4, 4), 'red').save(buffer, format='PNG')
    photo = 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()
    backup = {'personalInfo': {'fullName': 'Camille Test', 'photoUrl': photo}, 'theme': {'template': 'modern'}}
    response = client.post(f"/api/cv/{cv['id']}/import-json", json={'text': json.dumps(backup)})
    assert response.status_code == 200, response.text
    assert response.json()['content']['photo_data'] == photo
    saved = client.put(f"/api/cv/{cv['id']}/content", json=response.json())
    assert saved.status_code == 200, saved.text
    assert saved.json()['photo_url'].startswith('/api/uploads/cv_photos/')
    assert len(list((tmp_path / 'cv_photos').iterdir())) == 1
    assert client.post(f"/api/cv/{cv['id']}/undo", json={}).json()['photo_url'] is None


def test_rejects_non_image_embedded_photo(client, valid_payload):
    cv = create(client, valid_payload)
    response = client.put(f"/api/cv/{cv['id']}/content", json={
        'expected_updated_at': cv['updated_at'], 'content': {'photo_data': 'data:image/png;base64,YmFk'}})
    assert response.status_code == 422


@pytest.mark.parametrize('order,expected', [
    (['summary', 'interests', 'custom'], ['interets', 'custom']),
    (['summary', 'custom', 'interests'], ['custom', 'interets']),
])
def test_import_preserves_order_of_interest_and_custom_groups(order, expected):
    from app.services.cavi_import import from_json
    content = from_json({
        'personalInfo': {'fullName': 'Camille Test'},
        'interests': [{'name': 'Course'}],
        'customSections': [{'title': 'Publications', 'items': [{'title': 'Article'}]}],
        'theme': {'sectionOrder': order},
    })
    assert [section.kind for section in content.custom_sections] == expected
    assert content.sections_order.count('custom') == 1


def test_json_import_limit_counts_utf8_bytes():
    from pydantic import ValidationError
    from app.api.routers.cv_workspace import JsonImport
    # Accented content must follow the same byte limit as browser File.size.
    assert len(JsonImport(text='é' * 4000000).text) == 4000000
    with pytest.raises(ValidationError, match='8 Mo'):
        JsonImport(text='é' * 4000001)


def test_compose_repairs_experience_technology_promoted_to_global_skill(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    experience = {'job_title': 'Développeuse', 'company': 'Exemple', 'technologies': ['Laravel']}
    responses = iter([
        {'experiences': [experience], 'skills': [{'name': 'Laravel', 'category': 'outils'}]},
        {'experiences': [experience]},
    ])
    calls = []
    def complete(system, source, **kwargs):
        calls.append(system)
        return json.dumps(next(responses))
    monkeypatch.setattr(ai, '_complete', complete)
    response = client.post(f"/api/cv/{cv['id']}/compose", json={
        'prompt': 'Expérience : développeuse chez Exemple avec Laravel.'})
    assert response.status_code == 200, response.text
    assert len(calls) == 2
    content = response.json()['content']
    assert content['experiences'][0]['technologies'] == ['Laravel']
    assert not content.get('skills')
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_compose_refuses_persistently_misplaced_skill(client, valid_payload, monkeypatch):
    cv = create(client, valid_payload)
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    monkeypatch.setattr(ai, '_complete', lambda *args, **kwargs: json.dumps({
        'skills': [{'name': 'Laravel', 'category': 'outils'}]}))
    response = client.post(f"/api/cv/{cv['id']}/compose", json={
        'prompt': 'Expérience : développeuse chez Exemple avec Laravel.'})
    assert response.status_code == 503
    assert client.get(f"/api/cv/{cv['id']}").json() == cv


def test_explicit_and_existing_global_skills_are_not_removed():
    from app.services.cv_workspace_service import _misplaced_skills
    generated = {'experiences': [{'technologies': ['Laravel']}],
                 'skills': [{'name': 'Laravel', 'category': 'framework'}]}
    assert _misplaced_skills(generated, {'skills': []},
        'Expérience : Laravel chez Exemple.\nCompétences : Laravel') == []
    assert _misplaced_skills(generated, {'skills': []},
        'Expérience : Laravel chez Exemple. Compétences : Laravel') == []
    assert _misplaced_skills(generated, {'skills': []},
        'Expérience : développement chez Exemple.\nTechnologies : Laravel') == ['Laravel']
    assert _misplaced_skills(generated, {'skills': [{'name': 'Laravel'}]},
        'Expérience : Laravel chez Exemple.') == []


def test_three_compose_clicks_are_allowed_despite_improvement_and_internal_retries(client, valid_payload, monkeypatch, db_session):
    from app.services import ai_quota_service
    from app.api.device import _hash_device_id
    from app.core.config import settings
    from datetime import timedelta
    cv = create(client, valid_payload)
    path = f"/api/cv/{cv['id']}/compose"
    assert client.get(path + '/quota').json()['remaining'] == 3
    device = _hash_device_id(client.cookies.get(settings.DEVICE_COOKIE_NAME))
    user_id = db_session.cvs.find_one({'_id': cv['id']})['user_id']
    ai_quota_service.reserve_attempt(db_session, user_id, device, 'prior-improvement', 'improve_form')
    ai_quota_service.finalize_attempt(db_session, 'prior-improvement', 'succeeded')
    assert client.get(path + '/quota').json()['remaining'] == 3
    monkeypatch.setattr(ai, 'is_configured', lambda: True)
    calls = []
    def complete(*args, **kwargs):
        calls.append(1)
        if len(calls) % 2:
            return json.dumps({'skills': [{'name': 'Laravel', 'category': 'outils'}]})
        return json.dumps({'experiences': [{'job_title': 'Dev', 'company': 'Test', 'technologies': ['Laravel']}]})
    monkeypatch.setattr(ai, '_complete', complete)
    for remaining in [2, 1, 0]:
        response = client.post(path, json={'prompt': 'Expérience : développeuse Laravel chez Test.'})
        assert response.status_code == 200, response.text
        assert response.json()['quota']['remaining'] == remaining
    assert len(calls) == 6  # Two provider calls per action, but only three attempts.
    assert db_session.ai_generation_attempts.count_documents({'endpoint': 'generate'}) == 3
    assert client.post(path, json={'prompt': 'Expérience : développeuse Laravel chez Test.'}).status_code == 429
    assert len(calls) == 6
    assert client.get(path + '/quota').json()['remaining'] == 0
    future = ai_quota_service._utcnow() + timedelta(hours=24, seconds=1)
    monkeypatch.setattr(ai_quota_service, '_utcnow', lambda: future)
    assert client.get(path + '/quota').json()['remaining'] == 3


def test_compose_quota_is_private(client, valid_payload):
    cv = create(client, valid_payload)
    client.cookies.clear()
    path = f"/api/cv/{cv['id']}/compose/quota"
    assert client.get(path).status_code == 401
    _register_and_login(client, SECOND_USER_PAYLOAD)
    assert client.get(path).status_code == 404
