"""Ruolo 'consultazione': vede clienti/pratiche (GET 200) ma ogni scrittura sui dati
(POST/PUT/PATCH/DELETE) -> 403 con messaggio 'Accesso in sola consultazione...'."""
import json

import httpx
import pytest

CLERK_TEST_PATH = "/tmp/clerk_test.json"


def _tokens():
    with open(CLERK_TEST_PATH) as f:
        return json.load(f)


@pytest.fixture
def consult_client():
    from tests.conftest import API_URL
    tok = _tokens()["consult"]["token"]
    with httpx.Client(base_url=API_URL, timeout=30.0, headers={"Authorization": f"Bearer {tok}"}) as c:
        yield c


def test_consultazione_legge_ma_non_scrive(consult_client):
    # Lettura: 200
    r_get = consult_client.get("/clienti")
    assert r_get.status_code == 200, r_get.text

    # Scrittura: 403 col messaggio italiano atteso
    r_post = consult_client.post("/clienti", json={
        "ragione_sociale": "tscheck-consultazione-nonscritto", "codice_fiscale_piva": "TSCKCONS80A01H501Z",
    })
    assert r_post.status_code == 403, r_post.text
    assert "sola consultazione" in r_post.json()["detail"].lower()

    # Qualunque cliente esistente: PUT bloccato allo stesso modo.
    cid = r_get.json()[0]["id"]
    r_put = consult_client.put(f"/clienti/{cid}", json={
        "ragione_sociale": "non-deve-cambiare", "codice_fiscale_piva": "X",
    })
    assert r_put.status_code == 403, r_put.text
    assert "sola consultazione" in r_put.json()["detail"].lower()
