"""The tree is public, so it must not carry student numbers."""

from fastapi.testclient import TestClient

from app.constants import HIGHLIGHTED_NMEC
from app.core.config import settings
from app.tests.factories import make_user

API = settings.API_V1_STR


def test_public_tree_has_no_student_numbers(client: TestClient) -> None:
    make_user(1, "Patrão", nmec=111222)
    make_user(2, "Pedaço", nmec=333444, patrao_id=1)

    for params in ({}, {"root_id": 1}, {"depth": 1}):
        r = client.get(f"{API}/tree/", params=params)

        assert r.status_code == 200
        assert "Pedaço" in r.text
        for leaked in ("nmec", "111222", "333444"):
            assert leaked not in r.text


def test_tree_says_who_is_highlighted_without_the_number(client: TestClient) -> None:
    make_user(1, "Com destaque", nmec=HIGHLIGHTED_NMEC)
    make_user(2, "Outro número", nmec=1)
    make_user(3, "Sem número")

    r = client.get(f"{API}/tree/")

    assert {u["id"]: u["highlighted"] for u in r.json()["roots"]} == {1: True, 2: False, 3: False}
    assert str(HIGHLIGHTED_NMEC) not in r.text


def test_managers_still_get_the_student_number(auth_client: TestClient) -> None:
    make_user(1, "Ana", nmec=111222)

    assert auth_client.get(f"{API}/user/1").json()["nmec"] == 111222
