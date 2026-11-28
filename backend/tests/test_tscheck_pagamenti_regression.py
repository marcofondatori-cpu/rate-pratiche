"""Registra rate pagate (regression). Creates a TEST_ cliente + pratica via
/clienti/trova-o-crea + /pratiche, registers a batch payment via
POST /pratiche/{id}/pagamenti and checks the pratica/scadenze update."""
import uuid

import pytest


@pytest.fixture
def tscheck_pratica(admin_client):
    cf = f"TEST{uuid.uuid4().hex[:10].upper()}"
    cliente = admin_client.post("/clienti/trova-o-crea", json={
        "ragione_sociale": "TEST_pagamenti_regression", "codice_fiscale_piva": cf,
    }).json()
    pratica_body = {
        "cliente_id": cliente["id"], "tipo_atto": "Avviso Bonario", "numero_atto": f"TEST_{uuid.uuid4().hex[:8]}",
        "ente": "Agenzia delle Entrate", "data_prima_scadenza": "2026-12-10", "importo_totale": 1200,
        "numero_rate": 4, "cadenza_rate": "Mensile",
    }
    r = admin_client.post("/pratiche", json=pratica_body)
    assert r.status_code == 201, r.text
    yield r.json()


def test_registra_pagamenti_multipli_aggiorna_pratica(admin_client, tscheck_pratica):
    pratica = tscheck_pratica["pratica"]
    scadenze = tscheck_pratica["scadenze"]
    assert len(scadenze) == 4
    due = sorted(scadenze, key=lambda s: s["numero_rata"])[:2]
    body = {"pagamenti": [
        {"scadenza_id": s["id"], "data_pagamento": "2026-12-10", "note_pagamento": "tscheck pagato"} for s in due
    ]}
    r = admin_client.post(f"/pratiche/{pratica['id']}/pagamenti", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["aggiornate"] == 2
    assert out["stato_pratica"] == "Attiva"  # ancora 2 rate da pagare

    c = admin_client.get(f"/clienti/{pratica['cliente_id']}").json()
    pagate = [s for s in c["scadenze"] if s["pratica_id"] == pratica["id"] and s["stato"] == "Pagata"]
    assert len(pagate) == 2

    # bad request: scadenza not belonging to this pratica -> 422
    r_bad = admin_client.post(f"/pratiche/{pratica['id']}/pagamenti", json={
        "pagamenti": [{"scadenza_id": "not-a-real-id", "data_pagamento": "2026-12-10"}]
    })
    assert r_bad.status_code == 422, r_bad.text
