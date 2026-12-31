"""Deleting must not leave insígnias that a later member or role would inherit."""

from io import BytesIO
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.db.db import UserRole
from app.tests.factories import make_role, make_user, make_user_role

API = settings.API_V1_STR
BODY = {"name": "Nova Pessoa", "sex": "F", "start_year": 24}


def _roles_of(client: TestClient, user_id: int) -> list:
    return client.get(f"{API}/userrole/user/{user_id}").json()["items"]


# ---------------------------------------------------------------------- members


def test_deleting_a_member_deletes_only_their_insignias(auth_client: TestClient) -> None:
    make_role(".1.", "NEI")
    make_user(1, "Fica")
    make_user(2, "Sai")
    make_user_role(1, ".1.")
    make_user_role(2, ".1.", 21)
    make_user_role(2, ".1.", 22)

    assert auth_client.delete(f"{API}/user/2").status_code == 204

    assert [r["user_id"] for r in UserRole.find()] == [1]


def test_refused_delete_keeps_the_insignias(auth_client: TestClient) -> None:
    make_role(".1.", "NEI")
    make_user(1, "Patrão")
    make_user(2, "Pedaço", patrao_id=1)
    make_user_role(1, ".1.")

    assert auth_client.delete(f"{API}/user/1").status_code == 400

    assert len(_roles_of(auth_client, 1)) == 1


def test_new_member_does_not_inherit_insignias_left_by_old_deletes(
    auth_client: TestClient,
) -> None:
    """Entries left behind before this fix are still in the database."""
    make_role(".1.", "NEI")
    make_user(1, "Fica")
    make_user_role(5, ".1.")

    created = auth_client.post(f"{API}/user/", json=BODY).json()

    assert created["id"] == 6
    assert _roles_of(auth_client, created["id"]) == []


# ------------------------------------------------------------------------ roles


def test_cannot_delete_an_insignia_that_people_hold(auth_client: TestClient) -> None:
    make_role(".1.", "NEI")
    make_user(1)
    make_user(2)
    make_user_role(1, ".1.", 21)
    make_user_role(1, ".1.", 22)
    make_user_role(2, ".1.", 22)

    r = auth_client.delete(f"{API}/role/.1.")

    assert r.status_code == 400
    assert "2 membro(s)" in r.json()["detail"]
    assert auth_client.get(f"{API}/role/.1.").status_code == 200


def test_entries_of_deleted_members_do_not_block_deleting_an_insignia(
    auth_client: TestClient,
) -> None:
    make_role(".1.", "NEI")
    make_user_role(99, ".1.")

    assert auth_client.delete(f"{API}/role/.1.").status_code == 204
    assert UserRole.count_documents({}) == 0


@pytest.mark.parametrize(
    "parent,left_behind,expected",
    [("", ".4.", ".5."), ("", ".4.7.", ".5."), (".1.", ".1.3.", ".1.4."), (".1.", ".1.3.2.", ".1.4.")],
)
def test_new_insignia_does_not_take_a_number_people_still_hold(
    auth_client: TestClient, parent: str, left_behind: str, expected: str
) -> None:
    make_role(".1.", "NEI")
    make_user(1)
    make_user_role(1, left_behind)

    r = auth_client.post(f"{API}/role/", json={"name": "Vogal", "super_roles": parent})

    assert r.json()["id"] == expected


# ----------------------------------------------------------------------- photos


@pytest.fixture
def storage(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    from app.crud import crud_user
    from app.services import storage as storage_module

    mock = MagicMock(enabled=True)
    mock.upload_image.return_value = "https://cdn.test/new.jpg"
    monkeypatch.setattr(crud_user, "storage_client", mock)
    monkeypatch.setattr(storage_module, "storage_client", mock)
    return mock


def _png() -> bytes:
    buffer = BytesIO()
    Image.effect_noise((200, 200), 50).save(buffer, "PNG")
    return buffer.getvalue()


def _upload(client: TestClient, content: bytes):
    return client.put(f"{API}/user/1/image", files={"image": ("a.png", content, "image/png")})


@pytest.mark.parametrize(
    "content",
    [b"not an image", _png()[:2000], b"0" * (2 * 1024 * 1024 + 1)],
    ids=["not-an-image", "truncated", "too-big"],
)
def test_bad_photo_is_400_and_keeps_the_old_one(
    auth_client: TestClient, storage: MagicMock, content: bytes
) -> None:
    make_user(1, image="https://cdn.test/old.jpg")

    r = _upload(auth_client, content)

    assert r.status_code == 400
    assert r.json()["detail"]
    assert auth_client.get(f"{API}/user/1").json()["image"] == "https://cdn.test/old.jpg"
    storage.delete_image.assert_not_called()


def test_failed_upload_is_503(auth_client: TestClient, storage: MagicMock) -> None:
    make_user(1)
    storage.upload_image.return_value = None

    assert _upload(auth_client, _png()).status_code == 503


def test_request_without_a_photo_does_not_remove_the_current_one(
    auth_client: TestClient, storage: MagicMock
) -> None:
    make_user(1, image="https://cdn.test/old.jpg")

    r = auth_client.put(f"{API}/user/1/image", data={"remove": "false"})

    assert r.status_code == 400
    storage.delete_image.assert_not_called()
