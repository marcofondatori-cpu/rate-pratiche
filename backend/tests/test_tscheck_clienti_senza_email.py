"""Clienti senza email: un'email non valida viene rifiutata con messaggio in italiano;
salvando un'email valida su un cliente TEST_ la email viene salvata (e quindi il cliente
uscirebbe dall'elenco "senza email" lato UI)."""
import uuid

import pytest


@pytest.fixture
def cliente_senza_email(admin_client):
    cf = f"TSCKMAIL{uuid.uuid4().hex[:10].upper()}"
    r = admin_client.post("/clienti", json={"ragione_sociale": "tscheck-cliente-senza-email", "codice_fiscale_piva": cf})
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    yield cid, cf
    admin_client.put(f"/clienti/{cid}", json={"ragione_sociale": "tscheck-cliente-senza-email-done", "codice_fiscale_piva": cf})


def test_email_non_valida_rifiutata_in_italiano(admin_client, cliente_senza_email):
    cid, cf = cliente_senza_email
    r = admin_client.put(f"/clienti/{cid}", json={
        "ragione_sociale": "tscheck-cliente-senza-email", "codice_fiscale_piva": cf, "email": "non-e-una-email",
    })
    assert r.status_code == 422, r.text
    body = r.json()
    msg = str(body).lower()
    assert "email" in msg and ("non valida" in msg or "valido" in msg)


def test_email_valida_salvata_esce_da_senza_email(admin_client, cliente_senza_email):
    cid, cf = cliente_senza_email
    r = admin_client.put(f"/clienti/{cid}", json={
        "ragione_sociale": "tscheck-cliente-senza-email", "codice_fiscale_piva": cf, "email": "tscheck.cliente@example.com",
    })
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "tscheck.cliente@example.com"

    lista = admin_client.get("/clienti").json()
    item = next(c for c in lista if c["id"] == cid)
    assert item["email"] == "tscheck.cliente@example.com"
