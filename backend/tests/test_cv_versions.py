"""Tests du socle d'amelioration : versions chainees, Annuler/Retablir,
validateur anti-invention et application des propositions.
"""

SECOND_USER_PAYLOAD = {
    "full_name": "Nadia Lefevre",
    "email": "nadia@example.com",
    "password": "AutreMotDePasse1",
    "password_confirm": "AutreMotDePasse1",
    "accept_terms": True,
}


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _create_cv(client) -> int:
    return client.post("/api/cv", json={}).json()["id"]


def _seed(client, cv_id: int) -> None:
    """CV de travail : un resume et une experience avec une description."""
    client.patch(
        "/api/cv/{0}".format(cv_id),
        json={
            "first_name": "Camille",
            "last_name": "Moreau",
            "email": "camille@example.com",
            "professional_summary": "Participation au developpement de l'API de facturation chez Sofrecom.",
        },
    )
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[
            {
                "job_title": "Developpeur Backend",
                "company": "Sofrecom",
                "description": "Participation au developpement de l'API de facturation.",
                "is_current": True,
            }
        ],
    )


def _proposal(**overrides) -> dict:
    base = {
        "id": "p_1",
        "target": "experience:0.description",
        "before": "Participation au developpement de l'API de facturation.",
        "after": "Concu et deploye l'API de facturation.",
        "reason": "Verbe d'action en tete.",
    }
    base.update(overrides)
    return base


def _apply(client, cv_id: int, proposals, ids=None, source="content"):
    return client.post(
        "/api/cv/{0}/proposals/apply".format(cv_id),
        json={
            "proposals": proposals,
            "proposal_ids": ids if ids is not None else [item["id"] for item in proposals],
            "source": source,
        },
    )


# --------------------------------------------------------------------------
# Historique et propriete
# --------------------------------------------------------------------------


def test_versions_require_authentication(client):
    assert client.get("/api/cv/1/versions").status_code == 401


def test_versions_of_another_user_are_not_reachable(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    client.post("/api/auth/logout")
    _register_and_login(client, SECOND_USER_PAYLOAD)

    assert client.get("/api/cv/{0}/versions".format(cv_id)).status_code == 404
    assert client.post("/api/cv/{0}/undo".format(cv_id)).status_code == 404


def test_new_cv_has_no_history_and_nothing_to_undo(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    body = client.get("/api/cv/{0}/versions".format(cv_id)).json()

    assert body["versions"] == []
    assert body["can_undo"] is False
    assert body["can_redo"] is False


def test_undo_without_history_returns_conflict(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.post("/api/cv/{0}/undo".format(cv_id))

    assert response.status_code == 409


# --------------------------------------------------------------------------
# Application des propositions
# --------------------------------------------------------------------------


def test_apply_proposal_writes_the_new_text(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    response = _apply(client, cv_id, [_proposal()])

    assert response.status_code == 200
    body = response.json()
    assert len(body["applied"]) == 1
    assert body["rejected"] == []
    assert body["can_undo"] is True

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["experiences"][0]["description"] == "Concu et deploye l'API de facturation."


def test_apply_creates_a_baseline_then_the_new_version(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    _apply(client, cv_id, [_proposal()])

    history = client.get("/api/cv/{0}/versions".format(cv_id)).json()
    # Une ligne de base (etat d'avant) + la version resultante.
    assert len(history["versions"]) == 2
    assert history["versions"][-1]["source"] == "generation"
    assert history["versions"][-1]["parent_id"] is None
    assert history["versions"][0]["source"] == "content"
    assert history["versions"][0]["is_current"] is True


def test_only_selected_proposals_are_applied(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    proposals = [
        _proposal(),
        _proposal(
            id="p_2",
            target="summary",
            before="Participation au developpement de l'API de facturation chez Sofrecom.",
            after="Developpeur backend, specialise sur l'API de facturation chez Sofrecom.",
        ),
    ]
    _apply(client, cv_id, proposals, ids=["p_2"])

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["professional_summary"].startswith("Developpeur backend")
    # Non selectionnee : la description reste intacte.
    assert cv["experiences"][0]["description"] == "Participation au developpement de l'API de facturation."


def test_several_proposals_produce_a_single_version(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    proposals = [
        _proposal(),
        _proposal(
            id="p_2",
            target="summary",
            before="Participation au developpement de l'API de facturation chez Sofrecom.",
            after="Developpeur backend, specialise sur l'API de facturation chez Sofrecom.",
        ),
    ]
    _apply(client, cv_id, proposals)

    history = client.get("/api/cv/{0}/versions".format(cv_id)).json()
    assert len(history["versions"]) == 2  # ligne de base + une seule version fusionnee


# --------------------------------------------------------------------------
# Validateur anti-invention
# --------------------------------------------------------------------------


def test_invented_number_is_blocked(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    proposal = _proposal(after="Concu et deploye l'API de facturation utilisee par 3 equipes.")
    response = _apply(client, cv_id, [proposal])

    body = response.json()
    assert body["applied"] == []
    assert len(body["rejected"]) == 1
    assert "3" in body["rejected"][0]["blocked_reasons"][0]

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["experiences"][0]["description"] == proposal["before"]


def test_invented_company_is_blocked(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    proposal = _proposal(after="Concu et deploye l'API de facturation chez Capgemini.")
    body = _apply(client, cv_id, [proposal]).json()

    assert body["applied"] == []
    assert "Capgemini" in body["rejected"][0]["blocked_reasons"][0]


def test_entity_already_present_elsewhere_in_the_cv_is_allowed(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    # "Sofrecom" ne figure pas dans le `before` de cette experience, mais bien
    # dans le CV (nom de l'entreprise) : la reformulation reste legitime.
    proposal = _proposal(after="Concu et deploye l'API de facturation de Sofrecom.")
    body = _apply(client, cv_id, [proposal]).json()

    assert len(body["applied"]) == 1
    assert body["rejected"] == []


def test_stale_before_is_rejected(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    proposal = _proposal(before="Un texte qui n'est plus celui du CV.")
    body = _apply(client, cv_id, [proposal]).json()

    assert body["applied"] == []
    assert "ne correspond plus" in body["rejected"][0]["blocked_reasons"][0]


def test_unknown_target_is_rejected(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    body = _apply(client, cv_id, [_proposal(target="experience:9.description")]).json()

    assert body["applied"] == []
    assert body["rejected"][0]["blocked"] is True


def test_validate_endpoint_does_not_modify_the_cv(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    response = client.post(
        "/api/cv/{0}/proposals/validate".format(cv_id),
        json={"proposals": [_proposal(), _proposal(id="p_2", after="Gere 42 serveurs.")]},
    )

    assert response.status_code == 200
    proposals = response.json()["proposals"]
    assert proposals[0]["blocked"] is False
    assert proposals[1]["blocked"] is True

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["experiences"][0]["description"] == "Participation au developpement de l'API de facturation."
    assert client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"] == []


# --------------------------------------------------------------------------
# Annuler / Retablir
# --------------------------------------------------------------------------


def test_undo_restores_the_previous_text(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])

    response = client.post("/api/cv/{0}/undo".format(cv_id))

    assert response.status_code == 200
    assert response.json()["experiences"][0]["description"] == (
        "Participation au developpement de l'API de facturation."
    )
    assert client.get("/api/cv/{0}/versions".format(cv_id)).json()["can_redo"] is True


def test_redo_reapplies_the_undone_change(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])
    client.post("/api/cv/{0}/undo".format(cv_id))

    response = client.post("/api/cv/{0}/redo".format(cv_id))

    assert response.status_code == 200
    assert response.json()["experiences"][0]["description"] == "Concu et deploye l'API de facturation."


def test_redo_without_undo_returns_conflict(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])

    assert client.post("/api/cv/{0}/redo".format(cv_id)).status_code == 409


def test_a_new_change_clears_the_redo_slot(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])
    client.post("/api/cv/{0}/undo".format(cv_id))

    _apply(
        client,
        cv_id,
        [
            _proposal(
                id="p_9",
                target="summary",
                before="Participation au developpement de l'API de facturation chez Sofrecom.",
                after="Developpeur backend sur l'API de facturation chez Sofrecom.",
            )
        ],
    )

    assert client.get("/api/cv/{0}/versions".format(cv_id)).json()["can_redo"] is False


def test_undo_does_not_mutate_existing_versions(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])
    before_undo = client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"]

    client.post("/api/cv/{0}/undo".format(cv_id))
    after_undo = client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"]

    assert [v["id"] for v in before_undo] == [v["id"] for v in after_undo]
    # Seul le pointeur a bouge.
    assert before_undo[0]["is_current"] is True
    assert after_undo[0]["is_current"] is False


# --------------------------------------------------------------------------
# Restauration, epinglage, comparaison
# --------------------------------------------------------------------------


def test_restore_puts_the_cv_back_to_a_chosen_version(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])
    versions = client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"]
    baseline = versions[-1]["id"]

    response = client.post("/api/cv/{0}/versions/{1}/restore".format(cv_id, baseline))

    assert response.status_code == 200
    assert response.json()["experiences"][0]["description"] == (
        "Participation au developpement de l'API de facturation."
    )


def test_restore_with_an_unknown_version_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.post("/api/cv/{0}/versions/pas-un-objectid/restore".format(cv_id))

    assert response.status_code == 404


def test_pin_protects_a_version(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])
    version_id = client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"][-1]["id"]

    response = client.patch(
        "/api/cv/{0}/versions/{1}".format(cv_id, version_id), json={"pinned": True}
    )

    assert response.status_code == 200
    assert response.json()["pinned"] is True


def test_diff_lists_the_changed_targets(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])
    versions = client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"]

    response = client.get(
        "/api/cv/{0}/versions/diff".format(cv_id),
        params={"a": versions[-1]["id"], "b": versions[0]["id"]},
    )

    assert response.status_code == 200
    changes = response.json()["changes"]
    assert len(changes) == 1
    assert changes[0]["target"] == "experience:0.description"
    assert changes[0]["after"] == "Concu et deploye l'API de facturation."


def test_manual_snapshot_is_recorded(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    response = client.post(
        "/api/cv/{0}/versions".format(cv_id), json={"label": "Avant refonte", "source": "manual"}
    )

    assert response.status_code == 201
    assert response.json()["label"] == "Avant refonte"
    assert len(client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"]) == 2


def test_deleting_a_cv_removes_its_versions(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _apply(client, cv_id, [_proposal()])

    client.delete("/api/cv/{0}".format(cv_id))

    assert db_session.cv_versions.count_documents({"cv_id": cv_id}) == 0
