"""Recovery of /documenti/importa background jobs when the in-memory task is gone
(server restart) or never existed (legacy stuck row with no stored file).

GET /documenti/importa/{id} detects stato == 'in_corso' with the job_id missing from the
in-process _RUNNING set and either relaunches the reading (if the file bytes are still
stored) or marks the job 'errore' with an Italian message (if there is no file to relaunch).
"""
import os
import time
import uuid
from datetime import datetime, timezone

import pytest
from pymongo import MongoClient

MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "app")


@pytest.fixture
def import_jobs_col():
    mc = MongoClient(MONGO_URL)
    try:
        yield mc[DB_NAME]["import_jobs"]
    finally:
        mc.close()


def test_stuck_legacy_job_with_no_file_resolves_to_errore(admin_client, import_jobs_col):
    """A legacy job stuck 'in_corso' with no stored file (data never saved, or already
    purged) must not spin forever: the first GET after the process never ran it flips it
    to 'errore' with a user-facing Italian message."""
    job_id = f"tscheck-job-{uuid.uuid4().hex[:8]}"
    import_jobs_col.insert_one({
        "id": job_id,
        "filename": "tscheck_x.pdf",
        "stato": "in_corso",
        "errore": None,
        "risultato": None,
        "created_at": datetime.now(timezone.utc),
        # no "data" field at all -> nothing to relaunch
    })
    try:
        r = admin_client.get(f"/documenti/importa/{job_id}")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["stato"] == "errore", body
        assert body["errore"], "expected a non-empty Italian error message"
        # Italian wording from the fix, e.g. "La lettura si è interrotta. Riprova a caricare il documento."
        assert "riprova" in body["errore"].lower() or "interrotta" in body["errore"].lower()

        # persisted in Mongo too, not just the response
        row = import_jobs_col.find_one({"id": job_id})
        assert row["stato"] == "errore"
    finally:
        import_jobs_col.delete_one({"id": job_id})


def test_in_corso_job_with_stored_file_relaunches_after_restart(admin_client, import_jobs_col):
    """Simulates the customer bug: a job left 'in_corso' with its file bytes still stored
    (as happens across a backend restart) but with no in-memory asyncio task (job_id not in
    _RUNNING, since this test process never started one) must be relaunched on the next GET
    instead of staying 'in_corso' forever, and eventually reach completato/errore."""
    png_bytes = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108020000009077"
        "53de0000000c4944415408d763f8ffff3f0005fe02fea739666f0000000049454e44ae426082"
    )
    job_id = f"tscheck-job-{uuid.uuid4().hex[:8]}"
    import_jobs_col.insert_one({
        "id": job_id,
        "filename": "tscheck_restart.png",
        "stato": "in_corso",
        "errore": None,
        "risultato": None,
        "created_at": datetime.now(timezone.utc),
        "data": png_bytes,
        "mime": "image/png",
        "member": {"email": "tscheck@example.com"},
        "tentativi": 1,
    })
    try:
        # first GET: job_id is not in the server's in-memory _RUNNING set (no task was ever
        # started by this test, same as right after a backend restart) -> gets relaunched
        r = admin_client.get(f"/documenti/importa/{job_id}")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["stato"] in ("in_corso", "completato", "errore")

        deadline = time.time() + 90
        final = None
        while time.time() < deadline:
            g = admin_client.get(f"/documenti/importa/{job_id}")
            assert g.status_code == 200, g.text
            j = g.json()
            if j["stato"] in ("completato", "errore"):
                final = j
                break
            time.sleep(2)
        assert final is not None, "relaunched import job did not finish within 90s"
        assert final["stato"] in ("completato", "errore")
    finally:
        import_jobs_col.delete_one({"id": job_id})
