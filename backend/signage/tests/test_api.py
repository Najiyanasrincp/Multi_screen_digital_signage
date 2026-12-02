import io
import json
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from conftest import make_zip
from signage.models import MediaAsset, ScreenDevice


@pytest.mark.django_db
def test_operator_blocked_from_creating_playlist_and_uploading_bundle(auth_operator):
    """RBAC: OPERATOR cannot create playlists or upload ZIP bundles."""
    playlist_resp = auth_operator.post(
        "/api/playlists",
        {"name": "Hack", "theme_config": {}, "items": []},
        format="json",
    )
    assert playlist_resp.status_code == 403
    assert playlist_resp.data["error"]["code"] == "UNAUTHORIZED_ROLE"

    fake_zip = SimpleUploadedFile("x.zip", b"not-a-real-zip", content_type="application/zip")
    bundle_resp = auth_operator.post(
        "/api/media/upload-bundle",
        {"file": fake_zip},
        format="multipart",
    )
    assert bundle_resp.status_code == 403
    assert bundle_resp.data["error"]["code"] == "UNAUTHORIZED_ROLE"


@pytest.mark.django_db
def test_valid_vs_invalid_zip_bundle(auth_admin, admin_user):
    """Valid ZIP creates assets; malicious/invalid ZIP rolls back with INVALID_ZIP_BUNDLE."""
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
        b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    valid = make_zip(
        {
            "assets": [
                {
                    "title": "Hero",
                    "file": "hero.png",
                    "file_type": "IMAGE",
                    "duration_seconds": 7,
                }
            ]
        },
        {"hero.png": png_bytes},
    )
    ok = auth_admin.post("/api/media/upload-bundle", {"file": valid}, format="multipart")
    assert ok.status_code == 201
    assert ok.data["created"] == 1
    assert MediaAsset.objects.filter(title="Hero").exists()
    before = MediaAsset.objects.count()

    # Path traversal attempt
    evil_buf = io.BytesIO()
    with zipfile.ZipFile(evil_buf, "w") as zf:
        zf.writestr(
            "manifest.json",
            json.dumps(
                {
                    "assets": [
                        {
                            "title": "Evil",
                            "file": "../evil.png",
                            "file_type": "IMAGE",
                            "duration_seconds": 5,
                        }
                    ]
                }
            ),
        )
        zf.writestr("../evil.png", png_bytes)
    evil = SimpleUploadedFile("evil.zip", evil_buf.getvalue(), content_type="application/zip")
    bad = auth_admin.post("/api/media/upload-bundle", {"file": evil}, format="multipart")
    assert bad.status_code == 400
    assert bad.data["error"]["code"] == "INVALID_ZIP_BUNDLE"
    assert MediaAsset.objects.count() == before

    # Missing manifest
    no_manifest = SimpleUploadedFile(
        "bad.zip",
        _zip_bytes({"only.txt": b"hi"}),
        content_type="application/zip",
    )
    missing = auth_admin.post("/api/media/upload-bundle", {"file": no_manifest}, format="multipart")
    assert missing.status_code == 400
    assert missing.data["error"]["code"] == "INVALID_ZIP_BUNDLE"
    assert MediaAsset.objects.count() == before


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


@pytest.mark.django_db
def test_playlist_assignment_updates_screen(auth_admin, screen, playlist, media_asset):
    """Assigning a playlist updates ScreenDevice.active_playlist."""
    new_playlist_resp = auth_admin.post(
        "/api/playlists",
        {
            "name": "Secondary",
            "theme_config": {"background_color": "#000", "ticker_message": "New"},
            "items": [{"media_asset_id": str(media_asset.id), "duration_seconds": 3}],
        },
        format="json",
    )
    assert new_playlist_resp.status_code == 201
    new_id = new_playlist_resp.data["id"]

    assign = auth_admin.patch(
        f"/api/screens/{screen.id}/assign-playlist",
        {"playlist_id": new_id},
        format="json",
    )
    assert assign.status_code == 200
    screen.refresh_from_db()
    assert str(screen.active_playlist_id) == str(new_id)
    assert str(assign.data["active_playlist"]) == str(new_id)


@pytest.mark.django_db
def test_screen_heartbeat_tracking(api, screen):
    """POST /screens/{id}/ping updates is_online and last_ping_at."""
    screen.is_online = False
    screen.last_ping_at = None
    screen.save()

    resp = api.post(f"/api/screens/{screen.id}/ping")
    assert resp.status_code == 200
    assert resp.data["is_online"] is True
    assert resp.data["last_ping_at"] is not None

    screen.refresh_from_db()
    assert screen.is_online is True
    assert screen.last_ping_at is not None
    assert screen.last_ping_at <= timezone.now()

    missing = api.post("/api/screens/00000000-0000-0000-0000-000000000099/ping")
    assert missing.status_code == 404
    assert missing.data["error"]["code"] == "SCREEN_NOT_FOUND"