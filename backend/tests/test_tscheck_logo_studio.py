"""Logo per i PDF (admin-only). Uploads a tiny PNG as admin, checks 415 for a non-image
file and 403 for a collaboratore, then ALWAYS deletes the logo at the end so no logo is
left uploaded (per briefing instructions)."""
import base64

import pytest

# 1x1 transparent PNG
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


@pytest.fixture
def ensure_no_logo_left(admin_client):
    yield
    admin_client.delete("/studio/logo")


def test_logo_upload_rejects_non_image_and_collab(admin_client, collab_client, ensure_no_logo_left):
    # non-image upload -> 415
    r_bad = admin_client.post("/studio/logo", files={"file": ("notes.txt", b"hello world", "text/plain")})
    assert r_bad.status_code == 415, r_bad.text

    # collaboratore cannot upload -> 403
    r_collab = collab_client.post("/studio/logo", files={"file": ("logo.png", PNG_1PX, "image/png")})
    assert r_collab.status_code == 403, r_collab.text

    # admin uploads a valid PNG -> 200, presente true
    r_ok = admin_client.post("/studio/logo", files={"file": ("logo.png", PNG_1PX, "image/png")})
    assert r_ok.status_code == 200, r_ok.text
    assert r_ok.json()["presente"] is True

    info = admin_client.get("/studio/logo-info")
    assert info.status_code == 200
    assert info.json()["presente"] is True

    # the PDF header should now embed the image: logo bytes come back from GET /studio/logo
    got = admin_client.get("/studio/logo")
    assert got.status_code == 200
    assert got.headers["content-type"] == "image/png"

    # collaboratore cannot delete either -> 403, logo still present
    r_del_collab = collab_client.delete("/studio/logo")
    assert r_del_collab.status_code == 403, r_del_collab.text

    # admin deletes -> restores text header (presente false)
    r_del = admin_client.delete("/studio/logo")
    assert r_del.status_code == 200, r_del.text
    assert r_del.json()["presente"] is False

    info2 = admin_client.get("/studio/logo-info")
    assert info2.json()["presente"] is False
