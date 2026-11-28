"""Report mensile: GET /report/mensile.pdf?mese=YYYY-MM returns a PDF; an invalid month
(mese=2026-13) is rejected with 422."""
import pytest


def test_report_mensile_pdf_ok(admin_client):
    r = admin_client.get("/report/mensile.pdf", params={"mese": "2026-06"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf")


def test_report_mensile_mese_invalido_422(admin_client):
    r = admin_client.get("/report/mensile.pdf", params={"mese": "2026-13"})
    assert r.status_code == 422, r.text
