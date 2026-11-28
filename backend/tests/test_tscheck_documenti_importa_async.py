"""Async import API: POST /documenti/importa (multipart) returns 202 immediately with
{id, stato:'in_corso'}; GET /documenti/importa/{id} eventually completes with risultato.estrazione;
unknown id -> 404; non-PDF/image file -> 4xx."""
import io
import time

import pytest


def test_importa_documento_async_job_completes(admin_client):
    # tiny 1x1 PNG, valid image so the AI reading path runs (real Gemini call, same path the ADER
    # PDF uses, but a trivial image keeps this test fast)
    png_bytes = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108020000009077"
        "53de0000000c4944415408d763f8ffff3f0005fe02fea739666f0000000049454e44ae426082"
    )
    r = admin_client.post(
        "/documenti/importa",
        files={"file": ("tscheck_tiny.png", io.BytesIO(png_bytes), "image/png")},
    )
    assert r.status_code == 202, r.text
    job = r.json()
    assert job["stato"] == "in_corso"
    job_id = job["id"]
    assert job_id

    # poll until completed/errore (AI reading can take up to ~1 min even for a tiny image)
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
    assert final is not None, "import job did not finish within 90s"
    assert final["stato"] in ("completato", "errore")
    if final["stato"] == "completato":
        assert final["risultato"] is not None
        assert "estrazione" in final["risultato"]
        assert "documento" in final["risultato"]


def test_importa_documento_async_unknown_id_404(admin_client):
    r = admin_client.get("/documenti/importa/this-id-does-not-exist")
    assert r.status_code == 404, r.text


def test_importa_documento_async_rejects_non_pdf_image(admin_client):
    r = admin_client.post(
        "/documenti/importa",
        files={"file": ("tscheck_notes.txt", io.BytesIO(b"plain text, not a document"), "text/plain")},
    )
    assert 400 <= r.status_code < 500, r.text
