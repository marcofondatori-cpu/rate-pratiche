"""Criterion: bimonthly rottamazione-quinquies calendar (end-of-month dates, 54 installments)."""


def test_calendario_bimestrale_rottamazione(admin_client):
    body = {
        "data_prima_scadenza": "2026-07-31",
        "importo_totale": 5400,
        "numero_rate": 54,
        "cadenza_rate": "Bimestrale",
        "a_fine_trimestre": False,
        "tasso_interessi": 3,
        "decorrenza_interessi": "2026-08-01",
    }
    r = admin_client.post("/pratiche/anteprima", json=body)
    assert r.status_code == 200, r.text
    piano = r.json()
    assert len(piano) == 54
    by_n = {p["numero_rata"]: p for p in piano}

    assert by_n[1]["data_scadenza_effettiva"] == "2026-07-31"
    assert by_n[2]["data_scadenza_nominale"] == "2026-09-30"
    assert by_n[3]["data_scadenza_nominale"] == "2026-11-30"
    assert by_n[4]["data_scadenza_nominale"] == "2027-01-31"
    assert by_n[54]["data_scadenza_nominale"] == "2035-05-31"
