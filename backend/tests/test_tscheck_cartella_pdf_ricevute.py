"""Cartella PDF link and ricevute:
- POST /pratiche/{id}/documenti with form cartella_numero=<one in pratica.cartelle> -> 201
- cartella_numero not in the pratica's cartelle list -> 422
- paid rata: form scadenza_id upload -> ScadenzaRow.ricevuta_id gets set (visible via GET /clienti/{id})
"""
import io
import uuid

import pytest


@pytest.fixture
def tscheck_pratica_cartella(admin_client):
    cf = f"TEST{uuid.uuid4().hex[:10].upper()}"
    cliente = admin_client.post("/clienti/trova-o-crea", json={
        "ragione_sociale": "TEST_cartella_ricevute", "codice_fiscale_piva": cf,
    }).json()
    pratica_body = {
        "cliente_id": cliente["id"], "tipo_atto": "Cartella Esattoriale", "numero_atto": f"TEST_{uuid.uuid4().hex[:8]}",
        "ente": "ADER", "data_prima_scadenza": "2026-12-10", "importo_totale": 1000,
        "numero_rate": 2, "cadenza_rate": "Mensile", "cartelle": [{"numero": "TEST123"}],
    }
    r = admin_client.post("/pratiche", json=pratica_body)
    assert r.status_code == 201, r.text
    yield r.json()


def _pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def test_allega_cartella_pdf_link(admin_client, tscheck_pratica_cartella):
    pratica_id = tscheck_pratica_cartella["pratica"]["id"]

    r = admin_client.post(
        f"/pratiche/{pratica_id}/documenti",
        data={"cartella_numero": "TEST123"},
        files={"file": ("tscheck_cartella.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["cartella_numero"] == "TEST123"
    assert doc["pratica_id"] == pratica_id

    docs = admin_client.get(f"/pratiche/{pratica_id}/documenti").json()
    assert any(d["id"] == doc["id"] and d["cartella_numero"] == "TEST123" for d in docs)


def test_allega_cartella_numero_non_in_lista_422(admin_client, tscheck_pratica_cartella):
    pratica_id = tscheck_pratica_cartella["pratica"]["id"]
    r = admin_client.post(
        f"/pratiche/{pratica_id}/documenti",
        data={"cartella_numero": "NON_ESISTE_999"},
        files={"file": ("tscheck_cartella2.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")},
    )
    assert r.status_code == 422, r.text


def test_allega_ricevuta_rata_pagata_set_ricevuta_id(admin_client, tscheck_pratica_cartella):
    pratica = tscheck_pratica_cartella["pratica"]
    scadenze = tscheck_pratica_cartella["scadenze"]
    rata = scadenze[0]

    pay = admin_client.post(f"/pratiche/{pratica['id']}/pagamenti", json={
        "pagamenti": [{"scadenza_id": rata["id"], "data_pagamento": "2026-12-10"}]
    })
    assert pay.status_code == 200, pay.text

    r = admin_client.post(
        f"/pratiche/{pratica['id']}/documenti",
        data={"scadenza_id": rata["id"]},
        files={"file": ("tscheck_ricevuta.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["scadenza_id"] == rata["id"]

    c = admin_client.get(f"/clienti/{pratica['cliente_id']}").json()
    row = next(s for s in c["scadenze"] if s["id"] == rata["id"])
    assert row["ricevuta_id"] == doc["id"]


def test_allega_ricevuta_scadenza_non_appartenente_422(admin_client, tscheck_pratica_cartella):
    pratica_id = tscheck_pratica_cartella["pratica"]["id"]
    r = admin_client.post(
        f"/pratiche/{pratica_id}/documenti",
        data={"scadenza_id": "not-a-real-scadenza-id"},
        files={"file": ("tscheck_ricevuta2.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")},
    )
    assert r.status_code == 422, r.text
