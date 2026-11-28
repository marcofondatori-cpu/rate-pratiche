"""Criterion: Avviso Bonario plan must match AdE schedule (quarterly cadence, interest on
installments after the first, decorrenza = 1st day of 2nd month after notifica)."""


def test_anteprima_avviso_bonario_calcola_interessi_corretti(admin_client):
    body = {
        "data_prima_scadenza": "2026-10-23",
        "importo_totale": 14913.73,
        "numero_rate": 20,
        "cadenza_rate": "Trimestrale",
        "a_fine_trimestre": True,
        "tasso_interessi": 3.5,
        "decorrenza_interessi": "2026-09-01",  # primo giorno del 2° mese dopo luglio 2026
    }
    r = admin_client.post("/pratiche/anteprima", json=body)
    assert r.status_code == 200, r.text
    piano = r.json()
    assert len(piano) == 20

    rata1, rata2, rata3 = piano[0], piano[1], piano[2]

    assert rata1["numero_rata"] == 1
    assert rata1["data_scadenza_effettiva"] == "2026-10-23"
    assert rata1["interessi"] == 0
    assert rata1["quota_capitale"] == 745.81  # il resto del troncamento va sulla prima rata

    # Valori del piano ufficiale AdE "Determinazione dei versamenti rateali" (atto 17486472511)
    assert rata2["data_scadenza_effettiva"] == "2027-02-01"
    assert rata2["quota_capitale"] == 745.68
    assert rata2["interessi"] == 10.94
    assert round(rata2["importo_rata"], 2) == 756.62

    assert rata3["data_scadenza_effettiva"] == "2027-04-30"
    assert rata3["interessi"] == 17.30
    assert piano[3]["data_scadenza_effettiva"] == "2027-08-20"  # proroga 1–20 agosto
    assert piano[19]["data_scadenza_effettiva"] == "2031-07-31"
    assert piano[19]["interessi"] == 128.35

    for r_ in piano:
        assert "quota_capitale" in r_ and "interessi" in r_ and "importo_rata" in r_


def test_create_pratica_avviso_bonario_salva_totale_interessi(admin_client):
    import uuid
    cliente = admin_client.post("/clienti", json={
        "ragione_sociale": "tscheck-avviso-bonario-cliente",
        "codice_fiscale_piva": f"TSCHECKAB01{uuid.uuid4().hex[:6].upper()}",
    })
    assert cliente.status_code == 201, cliente.text
    cliente_id = cliente.json()["id"]

    pratica_body = {
        "cliente_id": cliente_id,
        "tipo_atto": "Avviso Bonario",
        "numero_atto": "tscheck-ab-001",
        "ente": "Agenzia delle Entrate",
        "data_notifica": "2026-07-20",
        "data_prima_scadenza": "2026-10-23",
        "importo_totale": 14913.73,
        "numero_rate": 20,
        "cadenza_rate": "Trimestrale",
        "a_fine_trimestre": True,
        "tasso_interessi": 3.5,
        "decorrenza_interessi": "2026-09-01",
    }
    r = admin_client.post("/pratiche", json=pratica_body)
    assert r.status_code == 201, r.text
    dettaglio = r.json()
    pratica = dettaglio["pratica"]
    assert pratica["totale_interessi"] > 0
    scadenze = dettaglio["scadenze"]
    assert len(scadenze) == 20
    assert scadenze[0]["interessi"] == 0
    assert any(s["interessi"] > 0 for s in scadenze[1:])
