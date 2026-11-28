"""Collaboratore limitato (referente TEST_RefLimitato): vede solo i clienti di cui e'
referente; BELLAGIO SRL (reale, altro referente) -> 404; un cliente creato da lui ha il
referente forzato a TEST_RefLimitato anche se ne manda uno diverso nel body."""
import json
import uuid

import httpx
import pytest

CLERK_TEST_PATH = "/tmp/clerk_test.json"
ATENA_BELLAGIO_ID = "e7f163db-fc6c-43b8-b5ed-ea0d64a0933f"


def _tokens():
    with open(CLERK_TEST_PATH) as f:
        return json.load(f)


@pytest.fixture
def limitato_client():
    from tests.conftest import API_URL
    tok = _tokens()["limitato"]["token"]
    with httpx.Client(base_url=API_URL, timeout=30.0, headers={"Authorization": f"Bearer {tok}"}) as c:
        yield c


def test_limitato_vede_solo_i_suoi_clienti(limitato_client):
    lista = limitato_client.get("/clienti").json()
    nomi = {c["ragione_sociale"] for c in lista}
    assert any(n.startswith("TEST_Cliente Limitato") for n in nomi), nomi
    assert all(not n.startswith("BELLAGIO") for n in nomi), nomi

    r_404 = limitato_client.get(f"/clienti/{ATENA_BELLAGIO_ID}")
    assert r_404.status_code == 404, r_404.text


def test_limitato_referente_forzato_alla_creazione(limitato_client):
    cf = f"TSCKLIMF{uuid.uuid4().hex[:10].upper()}"
    r = limitato_client.post("/clienti", json={
        "ragione_sociale": "tscheck-limitato-forzatura", "codice_fiscale_piva": cf,
        "referente_studio": "Un Altro Referente",
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["referente_studio"] == "TEST_RefLimitato", body
    cid = body["id"]
    # il limitato deve ora vederlo nella sua lista
    lista = limitato_client.get("/clienti").json()
    assert any(c["id"] == cid for c in lista)
    # cleanup: lo riporta a stato innocuo (non esiste delete, rinominiamo per non inquinare l'elenco di esempio)
    limitato_client.put(f"/clienti/{cid}", json={
        "ragione_sociale": "tscheck-limitato-forzatura-removed", "codice_fiscale_piva": cf,
        "referente_studio": "TEST_RefLimitato",
    })
