"""Criterion: Avviso bonario plan must equal the official AdE "Determinazione dei versamenti
rateali" plans (customer bug report) for the 3 real BELLAGIO SRL atti. Three distinct anteprima
calls, each checked against several rate pulled from the official PDFs."""


def test_caso1_atto_17486472511(admin_client):
    body = {
        "data_prima_scadenza": "2026-10-23",
        "importo_totale": 14913.73,
        "numero_rate": 20,
        "cadenza_rate": "Trimestrale",
        "a_fine_trimestre": True,
        "tasso_interessi": 3.5,
        "decorrenza_interessi": "2026-09-01",
    }
    r = admin_client.post("/pratiche/anteprima", json=body)
    assert r.status_code == 200, r.text
    piano = r.json()
    assert len(piano) == 20
    by_n = {p["numero_rata"]: p for p in piano}

    assert by_n[1]["data_scadenza_effettiva"] == "2026-10-23"
    assert by_n[1]["quota_capitale"] == 745.81
    assert by_n[1]["interessi"] == 0

    assert by_n[2]["data_scadenza_effettiva"] == "2027-02-01"
    assert by_n[2]["quota_capitale"] == 745.68
    assert by_n[2]["interessi"] == 10.94

    assert by_n[3]["data_scadenza_effettiva"] == "2027-04-30"
    assert by_n[3]["interessi"] == 17.30

    assert by_n[4]["data_scadenza_effettiva"] == "2027-08-20"
    assert by_n[4]["interessi"] == 23.88

    assert by_n[5]["data_scadenza_effettiva"] == "2027-11-02"

    assert by_n[7]["data_scadenza_effettiva"] == "2028-05-02"

    assert by_n[20]["data_scadenza_effettiva"] == "2031-07-31"
    assert by_n[20]["interessi"] == 128.35


def test_caso2_atto_10333822517(admin_client):
    body = {
        "data_prima_scadenza": "2025-09-22",
        "importo_totale": 5740.67,
        "numero_rate": 20,
        "cadenza_rate": "Trimestrale",
        "a_fine_trimestre": True,
        "tasso_interessi": 3.5,
        "decorrenza_interessi": "2025-08-01",
    }
    r = admin_client.post("/pratiche/anteprima", json=body)
    assert r.status_code == 200, r.text
    piano = r.json()
    by_n = {p["numero_rata"]: p for p in piano}

    # Lunedì dell'Angelo (Pasquetta) 2029 cade il 2 aprile: la rata 15 slitta al 3/4/2029
    assert by_n[15]["data_scadenza_effettiva"] == "2029-04-03"
    assert by_n[15]["interessi"] == 36.85

    assert by_n[13]["data_scadenza_effettiva"] == "2028-10-02"
    assert by_n[13]["interessi"] == 31.84


def test_caso3_atto_14411762413(admin_client):
    body = {
        "data_prima_scadenza": "2025-11-14",
        "importo_totale": 9064.95,
        "numero_rate": 20,
        "cadenza_rate": "Trimestrale",
        "a_fine_trimestre": True,
        "tasso_interessi": 3.5,
        "decorrenza_interessi": "2025-11-01",
    }
    r = admin_client.post("/pratiche/anteprima", json=body)
    assert r.status_code == 200, r.text
    piano = r.json()
    by_n = {p["numero_rata"]: p for p in piano}

    assert by_n[1]["data_scadenza_effettiva"] == "2025-11-14"
    assert by_n[1]["quota_capitale"] == 453.39

    assert by_n[2]["data_scadenza_effettiva"] == "2026-03-02"
    assert by_n[2]["interessi"] == 5.22

    assert by_n[20]["data_scadenza_effettiva"] == "2030-09-02"
    assert by_n[20]["interessi"] == 76.71
