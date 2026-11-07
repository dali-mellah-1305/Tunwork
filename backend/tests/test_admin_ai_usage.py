"""Tests des agregations et de la securite du monitoring de tokens IA (tokens.md §6/§7/§10).

Les scenarios sensibles aux bornes de date (D, E) appellent directement
`app.services.ai_usage_service` avec un `now` fige, pour rester deterministes
quel que soit le jour d'execution (une insertion "d'hier" ne doit pas
basculer de mois si les tests tournent le 1er). Les autres scenarios passent
par le client HTTP, comme le reste de la suite admin (`test_admin.py`).
"""

from datetime import datetime, timedelta, timezone

from app.services import admin_service, ai_usage_service

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_PASSWORD = "admin123"

AI_USAGE_ENDPOINTS = [
    "/api/admin/ai-usage/summary",
    "/api/admin/ai-usage/by-candidate",
    "/api/admin/ai-usage/by-model",
]


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _make_admin(db_session, email=ADMIN_EMAIL, password=ADMIN_PASSWORD):
    user, _created = admin_service.ensure_admin_user(db_session, email, password)
    return user


def _login_admin(client, db_session):
    _make_admin(db_session)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})


def _insert_usage(
    db_session,
    *,
    user_id,
    provider="nvidia",
    model="model-x",
    total_tokens=100,
    created_at,
    feature="summary",
):
    input_tokens = total_tokens // 2
    output_tokens = total_tokens - input_tokens
    db_session.ai_usage.insert_one(
        {
            "user_id": user_id,
            "cv_id": None,
            "feature": feature,
            "provider": provider,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "outcome": "success",
            "latency_ms": 50,
            "raw_usage": None,
            "created_at": created_at,
        }
    )


def _insert_user(db_session, user_id, full_name, email):
    now = datetime.now(timezone.utc)
    db_session.users.insert_one(
        {
            "_id": user_id,
            "full_name": full_name,
            "email": email,
            "password_hash": "x",
            "role": "USER",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
    )


# --------------------------------------------------------------------------
# Scenario F - acces non-admin, meme en appelant l'endpoint directement
# --------------------------------------------------------------------------


def test_ai_usage_routes_require_authentication(client):
    for path in AI_USAGE_ENDPOINTS:
        assert client.get(path).status_code == 401, path


def test_ai_usage_routes_reject_standard_user(client, valid_payload):
    _register_and_login(client, valid_payload)

    for path in AI_USAGE_ENDPOINTS:
        assert client.get(path).status_code == 403, path


def test_ai_usage_routes_accept_admin(client, db_session):
    _login_admin(client, db_session)

    for path in AI_USAGE_ENDPOINTS:
        assert client.get(path).status_code == 200, path


# --------------------------------------------------------------------------
# Base vide : zeros et listes vides, jamais une erreur
# --------------------------------------------------------------------------


def test_summary_is_zero_on_empty_database(client, db_session):
    _login_admin(client, db_session)

    body = client.get("/api/admin/ai-usage/summary").json()

    empty_totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}
    assert body["today"] == empty_totals
    assert body["month"] == empty_totals


def test_by_candidate_is_empty_on_empty_database(client, db_session):
    _login_admin(client, db_session)

    body = client.get("/api/admin/ai-usage/by-candidate").json()

    assert body == {"items": [], "total": 0, "page": 1, "page_size": 20}


def test_by_model_lists_cavi_references_without_fabricating_usage(client, db_session):
    _login_admin(client, db_session)

    body = client.get("/api/admin/ai-usage/by-model").json()

    cavi = [row for row in body['items'] if row['is_cavi_model']]
    assert {row['model'] for row in cavi} == set(ai_usage_service.CAVI_MODELS)
    assert all(row['today_tokens'] == row['month_tokens'] == 0 for row in body['items'])
    assert db_session.ai_usage.count_documents({}) == 0


# --------------------------------------------------------------------------
# Bout en bout HTTP : un enregistrement se retrouve dans les trois vues
# --------------------------------------------------------------------------


def test_a_single_record_appears_consistently_in_all_three_views(client, db_session):
    _login_admin(client, db_session)
    now = datetime.now(timezone.utc)
    _insert_user(db_session, 501, "Candidate Test", "candidate-test@example.com")
    _insert_usage(db_session, user_id=501, provider="nvidia", model="model-x", total_tokens=460, created_at=now)

    summary = client.get("/api/admin/ai-usage/summary").json()
    by_candidate = client.get("/api/admin/ai-usage/by-candidate").json()
    by_model = client.get("/api/admin/ai-usage/by-model").json()

    assert summary["today"]["total_tokens"] == 460
    assert summary["month"]["total_tokens"] == 460

    candidate_row = by_candidate["items"][0]
    assert candidate_row["user_id"] == 501
    assert candidate_row["full_name"] == "Candidate Test"
    assert candidate_row["email"] == "candidate-test@example.com"
    assert candidate_row["today_tokens"] == 460
    assert candidate_row["week_tokens"] == 460
    assert candidate_row["month_tokens"] == 460

    model_row = by_model["items"][0]
    assert model_row["provider"] == "nvidia"
    assert model_row["model"] == "model-x"
    assert model_row["today_tokens"] == 460
    assert model_row["month_tokens"] == 460


# --------------------------------------------------------------------------
# Scenario B - plusieurs candidats : totaux separes, somme = total global
# --------------------------------------------------------------------------


def test_totals_stay_separated_by_candidate_and_sum_matches_global(db_session):
    now = datetime(2026, 3, 15, 10, 0, tzinfo=timezone.utc)
    _insert_usage(db_session, user_id=101, total_tokens=300, created_at=now)
    _insert_usage(db_session, user_id=102, total_tokens=700, created_at=now)
    _insert_user(db_session, 101, "Candidat A", "a@example.com")
    _insert_user(db_session, 102, "Candidat B", "b@example.com")

    items, total = ai_usage_service.by_candidate(db_session, page=1, page_size=20, now=now)
    global_totals = ai_usage_service.summary(db_session, now=now)

    rows = {row["user_id"]: row for row in items}
    assert total == 2
    assert rows[101]["month_tokens"] == 300
    assert rows[101]["full_name"] == "Candidat A"
    assert rows[102]["month_tokens"] == 700

    assert sum(row["month_tokens"] for row in items) == global_totals["month"]["total_tokens"] == 1000


# --------------------------------------------------------------------------
# Scenario C - plusieurs modeles : regroupement correct, somme = total global
# --------------------------------------------------------------------------


def test_by_model_groups_correctly_and_sum_matches_global(db_session):
    now = datetime(2026, 3, 15, 10, 0, tzinfo=timezone.utc)
    _insert_usage(db_session, user_id=1, provider="nvidia", model="model-x", total_tokens=200, created_at=now)
    _insert_usage(db_session, user_id=2, provider="gemini", model="model-y", total_tokens=150, created_at=now)
    _insert_usage(db_session, user_id=3, provider="nvidia", model="model-x", total_tokens=50, created_at=now)

    items = ai_usage_service.by_model(db_session, now=now)
    global_totals = ai_usage_service.summary(db_session, now=now)

    rows = {(row["provider"], row["model"]): row for row in items}
    assert rows[("nvidia", "model-x")]["month_tokens"] == 250
    assert rows[("gemini", "model-y")]["month_tokens"] == 150
    assert sum(row["month_tokens"] for row in items) == global_totals["month"]["total_tokens"] == 400


# --------------------------------------------------------------------------
# Scenario D - changement de jour : exclu d'aujourd'hui, inclus dans le mois
# --------------------------------------------------------------------------


def test_yesterday_consumption_excluded_from_today_but_included_in_month(db_session):
    fixed_now = datetime(2026, 3, 15, 9, 0, tzinfo=timezone.utc)
    yesterday = fixed_now - timedelta(days=1)
    _insert_usage(db_session, user_id=1, total_tokens=500, created_at=yesterday)

    result = ai_usage_service.summary(db_session, now=fixed_now)

    assert result["today"]["total_tokens"] == 0
    assert result["month"]["total_tokens"] == 500


# --------------------------------------------------------------------------
# Scenario E - changement de mois : exclu d'aujourd'hui ET du mois
# --------------------------------------------------------------------------


def test_last_month_consumption_excluded_from_today_and_month(db_session):
    fixed_now = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)
    last_month = datetime(2026, 2, 28, 23, 0, tzinfo=timezone.utc)
    _insert_usage(db_session, user_id=1, total_tokens=500, created_at=last_month)

    result = ai_usage_service.summary(db_session, now=fixed_now)

    assert result["today"]["total_tokens"] == 0
    assert result["month"]["total_tokens"] == 0


# --------------------------------------------------------------------------
# Cohesion mathematique (tokens.md §6.4/§17) sur un jeu de donnees mixte
# --------------------------------------------------------------------------


def test_candidate_and_model_totals_both_reconcile_with_global_total(db_session):
    now = datetime(2026, 3, 15, 12, 0, tzinfo=timezone.utc)
    _insert_usage(db_session, user_id=1, provider="nvidia", model="model-x", total_tokens=120, created_at=now)
    _insert_usage(db_session, user_id=2, provider="gemini", model="model-y", total_tokens=340, created_at=now)
    _insert_usage(db_session, user_id=1, provider="gemini", model="model-y", total_tokens=80, created_at=now)

    global_total = ai_usage_service.summary(db_session, now=now)["month"]["total_tokens"]
    candidate_items, _ = ai_usage_service.by_candidate(db_session, page=1, page_size=20, now=now)
    model_items = ai_usage_service.by_model(db_session, now=now)

    assert global_total == 540
    assert sum(row["month_tokens"] for row in candidate_items) == global_total
    assert sum(row["month_tokens"] for row in model_items) == global_total


# --------------------------------------------------------------------------
# Pagination de la vue par candidat
# --------------------------------------------------------------------------


def test_by_candidate_respects_pagination_and_sort_order(db_session):
    now = datetime(2026, 3, 15, 12, 0, tzinfo=timezone.utc)
    _insert_usage(db_session, user_id=1, total_tokens=100, created_at=now)
    _insert_usage(db_session, user_id=2, total_tokens=300, created_at=now)
    _insert_usage(db_session, user_id=3, total_tokens=200, created_at=now)

    items, total = ai_usage_service.by_candidate(db_session, page=1, page_size=2, now=now)
    assert total == 3
    assert [row["user_id"] for row in items] == [2, 3]  # tri decroissant sur le mois

    items_page_2, total_page_2 = ai_usage_service.by_candidate(db_session, page=2, page_size=2, now=now)
    assert total_page_2 == 3
    assert [row["user_id"] for row in items_page_2] == [1]


def test_week_starts_on_monday_and_excludes_future_usage(db_session):
    now = datetime(2026, 9, 20, 12, tzinfo=timezone.utc)  # Sunday
    monday = datetime(2026, 9, 14, tzinfo=timezone.utc)
    for when, tokens in [(monday - timedelta(milliseconds=1), 100), (monday, 200),
                         (now, 300), (now + timedelta(seconds=1), 900)]:
        _insert_usage(db_session, user_id=1, total_tokens=tokens, created_at=when)
    rows, total = ai_usage_service.by_candidate(db_session, 1, 20, now)
    assert total == 1
    assert rows[0]['today_tokens'] == 300
    assert rows[0]['week_tokens'] == 500
    assert rows[0]['month_tokens'] == 600


def test_week_crossing_year_includes_candidate_with_no_usage_this_month(db_session):
    now = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)  # Friday
    _insert_usage(db_session, user_id=1, total_tokens=400,
                  created_at=datetime(2026, 12, 28, tzinfo=timezone.utc))
    _insert_usage(db_session, user_id=2, total_tokens=100, created_at=now)
    _insert_usage(db_session, user_id=3, total_tokens=900,
                  created_at=datetime(2026, 12, 27, tzinfo=timezone.utc))
    first, total = ai_usage_service.by_candidate(db_session, 1, 1, now)
    second, _ = ai_usage_service.by_candidate(db_session, 2, 1, now)
    assert total == 2
    assert first[0]['user_id'] == 2
    assert second[0]['user_id'] == 1
    assert second[0]['week_tokens'] == 400
    assert second[0]['month_tokens'] == second[0]['today_tokens'] == 0


def test_cavi_model_actual_usage_merges_with_catalog_once(db_session, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, 'GEMINI_API_KEY', 'fake-test-key')
    monkeypatch.setattr(settings, 'GEMINI_MODEL', 'gemini-3.6-flash')
    monkeypatch.setattr(settings, 'GEMINI_FALLBACK_MODELS', '')
    now = datetime(2026, 9, 20, 12, tzinfo=timezone.utc)
    _insert_usage(db_session, user_id=1, provider='gemini', model='gemini-3.6-flash',
                  total_tokens=120, created_at=now)
    _insert_usage(db_session, user_id=2, provider='gemini', model='gemini-3.6-flash',
                  total_tokens=80, created_at=now - timedelta(days=1))
    rows = ai_usage_service.by_model(db_session, now)
    matching = [row for row in rows if row['provider'] == 'gemini' and row['model'] == 'gemini-3.6-flash']
    assert len(matching) == 1
    assert matching[0]['is_cavi_model'] is True
    assert matching[0]['is_configured'] is True
    assert matching[0]['today_tokens'] == 120
    assert matching[0]['month_tokens'] == 200
    assert sum(row['month_tokens'] for row in rows) == 200
    other = next(row for row in rows if row['model'] == 'gemini-3.5-flash')
    assert other['is_configured'] is False
    assert other['month_tokens'] == 0
