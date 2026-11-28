"""Utente registrato senza studio (nuovo+clerk_test): GET /api/clienti -> 403 (tenant_member
richiede uno studio); /api/me conferma studio assente."""
import json

import httpx
import pytest

CLERK_TEST_PATH = "/tmp/clerk_test.json"


def _tokens():
    with open(CLERK_TEST_PATH) as f:
        return json.load(f)


@pytest.fixture
def nuovo_client():
    from tests.conftest import API_URL
    tok = _tokens()["nuovo"]["token"]
    with httpx.Client(base_url=API_URL, timeout=30.0, headers={"Authorization": f"Bearer {tok}"}) as c:
        yield c


def test_utente_senza_studio_bloccato_sui_dati(nuovo_client):
    me = nuovo_client.get("/me")
    assert me.status_code == 200, me.text
    assert me.json().get("studio") is None

    r = nuovo_client.get("/clienti")
    assert r.status_code == 403, r.text
