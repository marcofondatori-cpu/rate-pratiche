"""Criterion: rottamazione minimum installment of 100 EUR reduces the number of rate
(importo / rata_minima), both via the anteprima API directly and the full pratica creation."""


def test_anteprima_rata_minima_riduce_numero_rate(admin_client):
    body = {
        "data_prima_scadenza": "2026-07-31",
        "importo_totale": 2500,
        "numero_rate": 54,
        "cadenza_rate": "Bimestrale",
        "rata_minima": 100,
    }
    r = admin_client.post("/pratiche/anteprima", json=body)
    assert r.status_code == 200, r.text
    piano = r.json()
    assert len(piano) == 25  # 2500 // 100 = 25, invece delle 54 richieste
    assert round(sum(p["quota_capitale"] for p in piano), 2) == 2500.0


def test_pratica_rottamazione_rata_minima(admin_client):
    import uuid
    cliente = admin_client.post("/clienti", json={
        "ragione_sociale": "tscheck-rottamazione-rata-minima-cliente",
        "codice_fiscale_piva": f"TSCHECKRM01{uuid.uuid4().hex[:6].upper()}",
    })
    assert cliente.status_code == 201, cliente.text
    cliente_id = cliente.json()["id"]

    pratica_body = {
        "cliente_id": cliente_id,
        "tipo_atto": "Rottamazione",
        "numero_atto": "tscheck-rm-001",
        "ente": "ADER",
        "data_prima_scadenza": "2026-07-31",
        "importo_totale": 2500,
        "numero_rate": 54,
        "cadenza_rate": "Bimestrale",
        "rata_minima": 100,
    }
    r = admin_client.post("/pratiche", json=pratica_body)
    assert r.status_code == 201, r.text
    dettaglio = r.json()
    assert len(dettaglio["scadenze"]) == 25
