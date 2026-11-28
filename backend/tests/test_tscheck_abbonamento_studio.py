"""Abbonamento studio: POST /api/studi crea uno studio in_attesa_pagamento con l'utente
admin; con studio non attivo le API dati -> 402; POST /api/abbonamento/checkout restituisce
un checkout_url Stripe; POST /api/stripe/webhook senza firma valida -> 400;
GET /api/abbonamento/stato/{id} di un altro utente -> 404.

Uses the 'nuovo+clerk_test' fixture account (the briefing's make_test_users.py explicitly
resets it to studio-less on every run) and restores it to studio-less via direct Mongo
writes at the end, so later runs / other tests in this session keep seeing it with no studio.
"""
import json
import os

import httpx
import pytest
from pymongo import MongoClient

CLERK_TEST_PATH = "/tmp/clerk_test.json"
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "app")


def _tokens():
    with open(CLERK_TEST_PATH) as f:
        return json.load(f)


@pytest.fixture
def nuovo_client():
    from tests.conftest import API_URL
    tok = _tokens()["nuovo"]["token"]
    with httpx.Client(base_url=API_URL, timeout=30.0, headers={"Authorization": f"Bearer {tok}"}) as c:
        yield c


@pytest.fixture
def db():
    mc = MongoClient(MONGO_URL)
    try:
        yield mc[DB_NAME]
    finally:
        mc.close()


def test_abbonamento_ciclo_creazione_checkout_webhook_stato(nuovo_client, admin_client, db):
    uid = _tokens()["nuovo"]["user_id"]
    studio_id = None
    try:
        # 1) crea lo studio: in_attesa_pagamento, utente diventa admin.
        r = nuovo_client.post("/studi", json={"nome": "tscheck-studio-abbonamento"})
        assert r.status_code == 201, r.text
        studio = r.json()
        studio_id = studio["id"]
        assert studio["stato"] == "in_attesa_pagamento"

        me = nuovo_client.get("/me").json()
        assert me["role"] == "admin"
        assert me["studio"]["id"] == studio_id

        # 2) studio non attivo -> le API dati rispondono 402.
        r_dati = nuovo_client.get("/clienti")
        assert r_dati.status_code == 402, r_dati.text

        # 3) checkout Stripe -> un checkout_url valido.
        r_chk = nuovo_client.post("/abbonamento/checkout", json={"origin_url": "https://example.com"})
        assert r_chk.status_code == 200, r_chk.text
        chk = r_chk.json()
        assert chk["checkout_url"].startswith("http")
        session_id = chk["session_id"]

        # 4) webhook senza firma valida -> 400.
        r_hook = nuovo_client.post("/stripe/webhook", content=b"{}", headers={"stripe-signature": "bad"})
        assert r_hook.status_code == 400, r_hook.text

        # 5) stato pagamento richiesto da un altro utente (admin Atena) -> 404 (scoping per user_id).
        r_altro = admin_client.get(f"/abbonamento/stato/{session_id}")
        assert r_altro.status_code == 404, r_altro.text

        # lo stesso utente lo vede invece (non ancora pagato).
        r_proprio = nuovo_client.get(f"/abbonamento/stato/{session_id}")
        assert r_proprio.status_code == 200, r_proprio.text
        assert r_proprio.json()["studio_attivo"] is False
    finally:
        # Cleanup: rimuove lo studio tscheck- creato e la relativa transazione, e riporta
        # l'utente 'nuovo' allo stato senza studio (come lo ripristina make_test_users.py).
        if studio_id:
            db["studi"].delete_one({"id": studio_id})
            db["payment_transactions"].delete_many({"studio_id": studio_id})
        db["users"].update_one({"user_id": uid}, {"$set": {"studio_id": None, "role": None}})
