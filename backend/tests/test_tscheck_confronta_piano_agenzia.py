"""Criterion: comparing a pratica's installment plan with the Agency's plan document.
POST /pratiche/{id}/confronta reads the uploaded plan (PDF/image) and returns piano_documento;
PUT /pratiche/{id}/piano replaces unpaid installments with the document's and attaches the file.
Uses the AI document reader (15-30s)."""
import pathlib
import uuid

DOC_PATH = pathlib.Path("/app/.emergent/test_docs/rottamazione_test.png")


def _create_pratica(admin_client):
    cliente = admin_client.post("/clienti", json={
        "ragione_sociale": "tscheck-confronta-piano-cliente",
        "codice_fiscale_piva": f"TSCHECKCONF01{uuid.uuid4().hex[:6].upper()}",
    })
    assert cliente.status_code == 201, cliente.text
    cliente_id = cliente.json()["id"]

    pratica_body = {
        "cliente_id": cliente_id,
        "tipo_atto": "Rottamazione",
        "numero_atto": "tscheck-conf-001",
        "ente": "Agenzia delle Entrate",
        "data_prima_scadenza": "2027-01-31",
        "importo_totale": 1600,
        "numero_rate": 4,
        "cadenza_rate": "Trimestrale",
    }
    r = admin_client.post("/pratiche", json=pratica_body)
    assert r.status_code == 201, r.text
    return r.json()["pratica"]["id"]


def test_confronta_piano_estrae_rate_e_applica(admin_client):
    assert DOC_PATH.exists(), f"documento di prova mancante: {DOC_PATH}"
    pratica_id = _create_pratica(admin_client)

    with open(DOC_PATH, "rb") as f:
        files = {"file": ("rottamazione_test.png", f, "image/png")}
        r = admin_client.post(f"/pratiche/{pratica_id}/confronta", files=files, timeout=60)
    assert r.status_code == 200, r.text
    out = r.json()
    piano_doc = out["piano_documento"]
    assert len(piano_doc) == 4, f"attese 4 rate nel documento, trovate: {piano_doc}"
    assert out["documento"]["pratica_id"] == pratica_id

    # il documento deve risultare allegato alla pratica
    docs = admin_client.get(f"/pratiche/{pratica_id}/documenti")
    assert docs.status_code == 200
    assert any(d["id"] == out["documento"]["id"] for d in docs.json())

    # applica il piano dell'Agenzia: sostituisce le rate non pagate
    r2 = admin_client.put(f"/pratiche/{pratica_id}/piano", json={"rate": piano_doc})
    assert r2.status_code == 200, r2.text
    dettaglio = r2.json()
    assert dettaglio["pratica"]["numero_rate"] == len(piano_doc)
    scadenze_dates = sorted(s["data_scadenza_effettiva"] for s in dettaglio["scadenze"])
    doc_dates = sorted(r_["data_scadenza"] for r_ in piano_doc if r_["data_scadenza"])
    assert scadenze_dates == doc_dates
