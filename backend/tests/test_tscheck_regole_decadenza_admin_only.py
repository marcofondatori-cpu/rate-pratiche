"""Criterion: /regole decay rules are editable only by admin. Admin PUT succeeds and persists;
a collaboratore gets 403."""


def test_admin_can_update_regola(admin_client):
    r = admin_client.get("/regole-decadenza")
    assert r.status_code == 200, r.text
    regole = {x["tipo_atto"]: x for x in r.json()}
    assert len(regole) == 5
    originale = regole["Rottamazione"]

    nuovo = {"tipo_regola": "tolleranza", "soglia_rate": 0, "tolleranza_giorni": 9}
    r2 = admin_client.put("/regole-decadenza/Rottamazione", json=nuovo)
    assert r2.status_code == 200, r2.text
    assert r2.json()["tolleranza_giorni"] == 9

    try:
        r3 = admin_client.get("/regole-decadenza")
        assert r3.status_code == 200
        updated = {x["tipo_atto"]: x for x in r3.json()}
        assert updated["Rottamazione"]["tolleranza_giorni"] == 9
    finally:
        # restore original value so the global config isn't left mutated for other runs/users
        restore = {"tipo_regola": originale["tipo_regola"], "soglia_rate": originale["soglia_rate"],
                   "tolleranza_giorni": originale["tolleranza_giorni"]}
        admin_client.put("/regole-decadenza/Rottamazione", json=restore)


def test_collaboratore_non_puo_modificare_regola(collab_client):
    r = collab_client.put("/regole-decadenza/Rottamazione", json={
        "tipo_regola": "tolleranza", "soglia_rate": 0, "tolleranza_giorni": 5,
    })
    assert r.status_code == 403, r.text
