"""Criterion: Avviso bonario first due date is 60 days from notifica (30 days if received
'tramite lo studio'), excluding the summer suspension 1 Aug - 4 Sep, then rolled to the next
business day."""


def test_60_giorni_standard(admin_client):
    r = admin_client.get("/pratiche/prima-scadenza", params={"data_notifica": "2026-07-20"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["giorni"] == 60
    assert body["data_effettiva"] == "2026-10-23"


def test_30_giorni_tramite_studio(admin_client):
    r = admin_client.get("/pratiche/prima-scadenza", params={"data_notifica": "2026-07-20", "tramite_studio": True})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["giorni"] == 30
    assert body["data_effettiva"] == "2026-09-23"
