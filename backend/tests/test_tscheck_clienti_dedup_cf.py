"""Customer bug regression: importing several avvisi of the same contribuente must not
create duplicate clienti. Covers POST /clienti (409 on dup CF, incl. spaces/lowercase)
and POST /clienti/trova-o-crea (idempotent find-or-create)."""
import uuid

import pytest


def _cliente_body(cf: str, nome_suffix: str) -> dict:
    return {
        "ragione_sociale": f"TEST_dedup_{nome_suffix}",
        "codice_fiscale_piva": cf,
        "email": "tscheck-dedup@example.com",
        "referente_studio": None,
        "note": "tscheck fixture",
    }


@pytest.fixture
def created_cliente_ids(admin_client):
    ids = []
    yield ids
    for cid in ids:
        # no delete endpoint exposed for clienti; at minimum we never created pratiche/scadenze
        pass


def test_post_clienti_duplicate_cf_rejected_with_409(admin_client, created_cliente_ids):
    cf = f"TEST{uuid.uuid4().hex[:10].upper()}"
    r1 = admin_client.post("/clienti", json=_cliente_body(cf, "a"))
    assert r1.status_code == 201, r1.text
    created_cliente_ids.append(r1.json()["id"])

    # exact same CF -> 409
    r2 = admin_client.post("/clienti", json=_cliente_body(cf, "b"))
    assert r2.status_code == 409, r2.text

    # same CF with spaces + lowercase -> still 409 (normalized compare)
    spaced_lower = f" {cf.lower()[:4]} {cf.lower()[4:]} "
    r3 = admin_client.post("/clienti", json=_cliente_body(spaced_lower, "c"))
    assert r3.status_code == 409, r3.text


def test_trova_o_crea_cliente_is_idempotent_per_cf(admin_client, created_cliente_ids):
    cf = f"TEST{uuid.uuid4().hex[:10].upper()}"
    body = _cliente_body(cf, "x")

    r1 = admin_client.post("/clienti/trova-o-crea", json=body)
    assert r1.status_code == 200, r1.text
    id1 = r1.json()["id"]
    created_cliente_ids.append(id1)

    # second call with the SAME cf (different spacing/case, different ragione_sociale) -> same id, no new cliente
    body2 = _cliente_body(f"  {cf.lower()}  ", "y")
    r2 = admin_client.post("/clienti/trova-o-crea", json=body2)
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == id1, "trova-o-crea must return the existing cliente, not create a duplicate"

    # a brand-new cf creates a new cliente
    cf2 = f"TEST{uuid.uuid4().hex[:10].upper()}"
    r3 = admin_client.post("/clienti/trova-o-crea", json=_cliente_body(cf2, "z"))
    assert r3.status_code == 200, r3.text
    assert r3.json()["id"] != id1
    created_cliente_ids.append(r3.json()["id"])

    # list should contain exactly one row for cf (search by cf)
    rlist = admin_client.get("/clienti", params={"q": cf})
    assert rlist.status_code == 200
    matches = [c for c in rlist.json() if c["codice_fiscale_piva"] == cf]
    assert len(matches) == 1, f"expected exactly one cliente for cf {cf}, got {matches}"
