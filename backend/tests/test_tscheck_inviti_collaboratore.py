"""Invito collaboratore via email: POST /api/inviti crea l'invito (solo @example.com),
elenco con stato e Annulla, un non-admin riceve 403, gli inviti di uno studio non
compaiono nell'altro."""
import json
import uuid

import httpx
import pytest

CLERK_TEST_PATH = "/tmp/clerk_test.json"


def _tokens():
    with open(CLERK_TEST_PATH) as f:
        return json.load(f)


@pytest.fixture
def studiob_client():
    from tests.conftest import API_URL
    tok = _tokens()["studiob"]["token"]
    with httpx.Client(base_url=API_URL, timeout=30.0, headers={"Authorization": f"Bearer {tok}"}) as c:
        yield c


def test_invito_crea_lista_e_annulla(admin_client, studiob_client):
    email = f"tscheck-invito-{uuid.uuid4().hex[:8]}@example.com"
    r = admin_client.post("/inviti", json={"email": email, "role": "collaboratore", "origin_url": "https://example.com"})
    assert r.status_code == 201, r.text
    invito = r.json()
    assert invito["email"] == email
    assert invito["stato"] == "inviato"

    lista = admin_client.get("/inviti").json()
    assert any(i["email"] == email for i in lista)

    # Non compare nell'elenco inviti dello studio B (isolamento).
    lista_b = studiob_client.get("/inviti").json()
    assert all(i["email"] != email for i in lista_b)

    # Annulla
    r_del = admin_client.delete(f"/inviti/{email}")
    assert r_del.status_code == 200, r_del.text
    assert r_del.json()["stato"] == "annullato"


def test_invito_vietato_a_non_admin(collab_client):
    email = f"tscheck-invito-vietato-{uuid.uuid4().hex[:8]}@example.com"
    r = collab_client.post("/inviti", json={"email": email, "role": "collaboratore", "origin_url": "https://example.com"})
    assert r.status_code == 403, r.text
