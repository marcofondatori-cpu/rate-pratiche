"""PDF piano criterion (READ ONLY against the real BELLAGIO SRL data - no mutation,
only GET/download): /piano.pdf for all pratiche, for one pratica with ?pratica_id,
?solo_da_pagare=true for only unpaid rate, and 404 for an unknown cliente."""
BELLAGIO_ID = "e7f163db-fc6c-43b8-b5ed-ea0d64a0933f"


def test_piano_pdf_all_pratiche(admin_client):
    r = admin_client.get(f"/clienti/{BELLAGIO_ID}/piano.pdf")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert len(r.content) > 500


def test_piano_pdf_single_pratica(admin_client):
    c = admin_client.get(f"/clienti/{BELLAGIO_ID}").json()
    pratica_id = c["pratiche"][0]["id"]
    r = admin_client.get(f"/clienti/{BELLAGIO_ID}/piano.pdf", params={"pratica_id": pratica_id})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"


def test_piano_pdf_solo_da_pagare(admin_client):
    r = admin_client.get(f"/clienti/{BELLAGIO_ID}/piano.pdf", params={"solo_da_pagare": "true"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"


def test_piano_pdf_unknown_cliente_404(admin_client):
    r = admin_client.get("/clienti/does-not-exist-id/piano.pdf")
    assert r.status_code == 404, r.text
