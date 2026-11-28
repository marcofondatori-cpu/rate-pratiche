"""Separazione dati tra studi: admin di TEST_Studio B non vede i dati dello studio Atena
(un cliente reale, e7f163db-fc6c-43b8-b5ed-ea0d64a0933f = BELLAGIO SRL) e viceversa; un
POST col body contenente studio_id non puo' far scrivere nello studio di un altro."""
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
def studiob_client():
    from tests.conftest import API_URL
    tok = _tokens()["studiob"]["token"]
    with httpx.Client(base_url=API_URL, timeout=30.0, headers={"Authorization": f"Bearer {tok}"}) as c:
        yield c


def test_studio_b_admin_cannot_see_atena_data(studiob_client, admin_client):
    # TEST_Studio B admin requesting the real Atena client by id -> 404 (tenant-scoped query).
    r = studiob_client.get(f"/clienti/{ATENA_BELLAGIO_ID}")
    assert r.status_code == 404, r.text

    # Lista clienti di TEST_Studio B non contiene nessun cliente Atena (es. BELLAGIO SRL).
    lista_b = studiob_client.get("/clienti").json()
    assert all(c["id"] != ATENA_BELLAGIO_ID for c in lista_b)
    assert all("BELLAGIO SRL" != c["ragione_sociale"] for c in lista_b)

    # Reciprocamente: l'admin di Atena non vede i dati creati nello studio B (fixture tscheck-).
    cf_b = f"TSCKSEPB{uuid.uuid4().hex[:10].upper()}"
    cliente_b = studiob_client.post("/clienti", json={
        "ragione_sociale": "tscheck-separazione-studiob", "codice_fiscale_piva": cf_b,
    })
    assert cliente_b.status_code == 201, cliente_b.text
    cid_b = cliente_b.json()["id"]
    try:
        r_atena = admin_client.get(f"/clienti/{cid_b}")
        assert r_atena.status_code == 404, r_atena.text
        lista_atena = admin_client.get("/clienti").json()
        assert all(c["id"] != cid_b for c in lista_atena)
    finally:
        # cleanup: elimina solo il cliente appena creato, nello studio corretto (studiob_client).
        studiob_client.put(f"/clienti/{cid_b}", json={
            "ragione_sociale": "tscheck-separazione-studiob-removed", "codice_fiscale_piva": cf_b,
        })


def test_studio_id_in_body_cannot_change_tenant(studiob_client, admin_client):
    """Anche forzando uno studio_id estraneo (atena) nel body, il cliente resta nello
    studio del token (test-studio-b): l'admin Atena non deve mai vederlo."""
    r = studiob_client.post("/clienti", json={
        "ragione_sociale": "tscheck-separazione-forzatura", "codice_fiscale_piva": f"TSCKFORZ{uuid.uuid4().hex[:10].upper()}",
        "studio_id": "atena",
    })
    assert r.status_code == 201, r.text
    created = r.json()
    cid = created["id"]
    try:
        # Visibile dal lato giusto (studio B)...
        assert studiob_client.get(f"/clienti/{cid}").status_code == 200
        # ...ma MAI dal lato Atena, nonostante il body avesse studio_id="atena".
        r_atena = admin_client.get(f"/clienti/{cid}")
        assert r_atena.status_code == 404, r_atena.text
        lista_atena = admin_client.get("/clienti").json()
        assert all(c["id"] != cid for c in lista_atena)
    finally:
        studiob_client.put(f"/clienti/{cid}", json={
            "ragione_sociale": "tscheck-separazione-forzatura-removed", "codice_fiscale_piva": created["codice_fiscale_piva"],
        })
