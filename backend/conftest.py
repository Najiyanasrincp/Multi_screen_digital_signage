import io
import json
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from signage.models import MediaAsset, Playlist, ScreenDevice, User


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email="admin@test.com",
        name="Admin",
        password="adminpass",
        role=User.Role.ADMIN,
    )


@pytest.fixture
def operator_user(db):
    return User.objects.create_user(
        email="op@test.com",
        name="Operator",
        password="oppass",
        role=User.Role.OPERATOR,
    )


@pytest.fixture
def auth_admin(api, admin_user):
    resp = api.post("/api/auth/login", {"email": "admin@test.com", "password": "adminpass"}, format="json")
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['tokens']['access']}")
    return api


@pytest.fixture
def auth_operator(api, operator_user):
    resp = api.post("/api/auth/login", {"email": "op@test.com", "password": "oppass"}, format="json")
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['tokens']['access']}")
    return api


@pytest.fixture
def media_asset(admin_user):
    return MediaAsset.objects.create(
        uploaded_by=admin_user,
        title="Slide A",
        file_type=MediaAsset.FileType.IMAGE,
        file_url="/media/slide-a.png",
        duration_seconds=5,
    )


@pytest.fixture
def playlist(media_asset):
    return Playlist.objects.create(
        name="Demo Playlist",
        theme_config={
            "background_color": "#111111",
            "font_style": "sans",
            "transition_effect": "fade",
            "ticker_message": "Hello",
        },
        items=[{"media_asset_id": str(media_asset.id), "duration_seconds": 5}],
    )


@pytest.fixture
def screen(operator_user, playlist):
    return ScreenDevice.objects.create(
        operator=operator_user,
        screen_code="TEST-01",
        name="Test Screen",
        location="Lab",
        orientation=ScreenDevice.Orientation.LANDSCAPE,
        active_playlist=playlist,
    )


def make_zip(manifest: dict, files: dict[str, bytes]) -> SimpleUploadedFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
        for name, data in files.items():
            zf.writestr(name, data)
    return SimpleUploadedFile("bundle.zip", buf.getvalue(), content_type="application/zip")