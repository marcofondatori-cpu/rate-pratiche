"""Existing duplicates merged (READ ONLY): exactly one BELLAGIO SRL cliente with the 6
Avviso Bonario pratiche cited in the customer_case. This test only reads - no writes,
no deletes, no payments - on the real seeded customer data."""
BELLAGIO_ID = "e7f163db-fc6c-43b8-b5ed-ea0d64a0933f"
BELLAGIO_CF = "01606730479"
EXPECTED_ATTI = {"14411762413", "17486472511", "10333822517", "11275682315", "04588762510", "07774562511"}


def test_bellagio_srl_merged_into_one_cliente(admin_client):
    r = admin_client.get("/clienti", params={"q": "BELLAGIO"})
    assert r.status_code == 200, r.text
    rows = [c for c in r.json() if c["codice_fiscale_piva"] == BELLAGIO_CF]
    assert len(rows) == 1, f"expected exactly one BELLAGIO SRL cliente, found {len(rows)}: {rows}"
    assert rows[0]["id"] == BELLAGIO_ID
    assert rows[0]["ragione_sociale"] == "BELLAGIO SRL"


def test_bellagio_srl_has_six_avviso_bonario_pratiche(admin_client):
    r = admin_client.get(f"/clienti/{BELLAGIO_ID}")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["cliente"]["codice_fiscale_piva"] == BELLAGIO_CF
    pratiche = data["pratiche"]
    assert len(pratiche) == 6, f"expected 6 pratiche, got {len(pratiche)}"
    numeri_atto = {p["numero_atto"] for p in pratiche}
    assert numeri_atto == EXPECTED_ATTI, f"mismatch: {numeri_atto}"
    assert all(p["tipo_atto"] == "Avviso Bonario" for p in pratiche)
