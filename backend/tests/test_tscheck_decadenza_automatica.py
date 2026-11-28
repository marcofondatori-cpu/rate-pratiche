"""Criterion: a Cartella Esattoriale with 10 overdue unpaid monthly installments auto-decays
(soglia 8); manual reactivation to Attiva must not re-decay; per-pratica soglia override works."""
import uuid


def _create_pratica_10_rate_scadute(admin_client, suffix):
    cliente = admin_client.post("/clienti", json={
        "ragione_sociale": f"tscheck-decadenza-cliente-{suffix}",
        "codice_fiscale_piva": f"TSCHECKDEC{suffix}{uuid.uuid4().hex[:6].upper()}",
    })
    assert cliente.status_code == 201, cliente.text
    cliente_id = cliente.json()["id"]

    pratica_body = {
        "cliente_id": cliente_id,
        "tipo_atto": "Cartella Esattoriale",
        "numero_atto": f"tscheck-dec-{suffix}",
        "ente": "ADER",
        "data_prima_scadenza": "2025-01-10",  # all 10 monthly installments are in the past
        "importo_totale": 10000,
        "numero_rate": 10,
        "cadenza_rate": "Mensile",
    }
    r = admin_client.post("/pratiche", json=pratica_body)
    assert r.status_code == 201, r.text
    return r.json()["pratica"]["id"]


def test_decadenza_automatica_oltre_soglia(admin_client):
    pratica_id = _create_pratica_10_rate_scadute(admin_client, "a")

    r = admin_client.get("/decadenza")
    assert r.status_code == 200, r.text
    items = {it["pratica_id"]: it for it in r.json()}
    assert pratica_id in items, "la pratica tscheck con 10 rate scadute deve comparire nel pannello decadenza"
    item = items[pratica_id]
    assert item["livello"] == "superato"
    assert item["decaduta_auto"] is True
    assert item["stato_pratica"] == "Decaduta"


def test_riattivazione_manuale_non_ridecade(admin_client):
    pratica_id = _create_pratica_10_rate_scadute(admin_client, "b")

    r = admin_client.get("/decadenza")
    assert r.status_code == 200
    items = {it["pratica_id"]: it for it in r.json()}
    assert items[pratica_id]["stato_pratica"] == "Decaduta"

    # riattiva manualmente
    r2 = admin_client.patch(f"/pratiche/{pratica_id}/stato", json={"stato_pratica": "Attiva"})
    assert r2.status_code == 200, r2.text
    assert r2.json()["stato_pratica"] == "Attiva"

    # rivaluta: non deve ridecadere
    r3 = admin_client.get("/decadenza")
    assert r3.status_code == 200
    items3 = {it["pratica_id"]: it for it in r3.json()}
    if pratica_id in items3:
        assert items3[pratica_id]["stato_pratica"] == "Attiva", "non deve ridecadere dopo riattivazione manuale"
    # else: la pratica attiva senza più superamento valido non compare più, anch'esso accettabile


def test_soglia_decadenza_per_pratica(admin_client):
    pratica_id = _create_pratica_10_rate_scadute(admin_client, "c")
    r = admin_client.patch(f"/pratiche/{pratica_id}/soglia", json={"soglia_decadenza": 5})
    assert r.status_code == 200, r.text
    assert r.json()["soglia_decadenza"] == 5
