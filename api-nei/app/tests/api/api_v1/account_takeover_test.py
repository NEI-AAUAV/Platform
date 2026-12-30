"""An unverified or superseded password must never open somebody else's account."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.api_v1.auth import register as register_module
from app.api.api_v1.auth._deps import hash_password
from app.api.api_v1.auth.oidc import get_or_create_user_from_oidc
from app.core.config import settings
from app.models.device_login import DeviceLogin
from app.models.user import User
from app.models.user.user_email import UserEmail

AUTH = f"{settings.API_V1_STR}/auth"
EMAIL = "victim@example.com"
PASSWORD = "planted-password"
USERINFO = {
    "sub": "victim-sub",
    "email": EMAIL,
    "email_verified": True,
    "first_name": "Real",
    "last_name": "Owner",
    "scopes": ["admin"],
}


def _account(db: Session, *, active: bool, sub: str | None = None) -> User:
    created = datetime.now() - 2 * settings.CONFIRMATION_TOKEN_EXPIRE
    user = User(
        name="Planted",
        surname="Account",
        hashed_password=hash_password(PASSWORD),
        authentik_sub=sub,
        created_at=created,
        updated_at=created,
    )
    db.add(user)
    db.flush()
    db.add(UserEmail(user_id=user.id, email=EMAIL, active=active))
    db.commit()
    return user


def _open_session(db: Session, user: User) -> None:
    now = datetime.now(timezone.utc)
    db.add(
        DeviceLogin(
            user_id=user.id,
            session_id=1,
            refreshed_at=now,
            expires_at=now + timedelta(hours=1),
        )
    )
    db.commit()


def _sessions(db: Session, user: User) -> list[DeviceLogin]:
    return list(db.scalars(select(DeviceLogin).where(DeviceLogin.user_id == user.id)))


def _login(client: TestClient):
    return client.post(f"{AUTH}/login", data={"username": EMAIL, "password": PASSWORD})


def _register(client: TestClient):
    return client.post(
        f"{AUTH}/register",
        json={"name": "New", "surname": "User", "email": EMAIL, "password": PASSWORD},
    )


@pytest.fixture
def sent_emails(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    sent: list[tuple] = []

    async def record(*args) -> None:
        sent.append(args)

    monkeypatch.setattr(settings, "EMAIL_ENABLED", True)
    monkeypatch.setattr(register_module, "_send_verification_token", record)
    return sent


def test_password_login_requires_a_confirmed_email(client: TestClient, db: Session) -> None:
    _account(db, active=False)

    r = _login(client)

    assert r.status_code == 401
    assert "refresh" not in r.cookies


def test_password_login_is_refused_once_linked_to_authentik(
    client: TestClient, db: Session
) -> None:
    """Also covers accounts linked before this rule existed."""
    _account(db, active=True, sub="victim-sub")

    assert _login(client).status_code == 401


@pytest.mark.parametrize("active", [True, False])
def test_planted_password_stops_working_when_the_owner_signs_in(
    client: TestClient, db: Session, active: bool
) -> None:
    planted = _account(db, active=active)

    owner = get_or_create_user_from_oidc(db, USERINFO)

    assert owner.id == planted.id
    assert owner.scopes == ["admin"]
    assert _login(client).status_code == 401


def test_linking_ends_sessions_opened_before_it(db: Session) -> None:
    planted = _account(db, active=True)
    _open_session(db, planted)

    get_or_create_user_from_oidc(db, USERINFO)

    assert _sessions(db, planted) == []


def test_later_sign_ins_keep_the_other_devices_signed_in(db: Session) -> None:
    owner = _account(db, active=True, sub="victim-sub")
    _open_session(db, owner)

    get_or_create_user_from_oidc(db, USERINFO)

    assert len(_sessions(db, owner)) == 1


def test_linking_confirms_the_email(db: Session) -> None:
    """Otherwise /register would see an expired sign-up and delete the account."""
    owner = _account(db, active=False)

    get_or_create_user_from_oidc(db, USERINFO)

    email = db.scalars(select(UserEmail).where(UserEmail.user_id == owner.id)).one()
    assert email.active


def test_register_never_replaces_a_linked_account(client: TestClient, db: Session) -> None:
    owner = _account(db, active=False, sub="victim-sub")

    r = _register(client)

    assert r.status_code == 409
    assert db.get(User, owner.id) is not None


def test_register_opens_no_session_before_the_email_is_confirmed(
    client: TestClient, db: Session, sent_emails: list[tuple]
) -> None:
    r = _register(client)

    assert r.status_code == 200
    assert "access_token" not in r.json()
    assert "refresh" not in r.cookies
    email = db.scalars(select(UserEmail).where(UserEmail.email == EMAIL)).one()
    assert not email.active
    assert len(sent_emails) == 1
    assert _login(client).status_code == 401


def test_confirmed_password_account_can_still_sign_in(
    client: TestClient, db: Session, sent_emails: list[tuple]
) -> None:
    _register(client)
    user_id = db.scalars(select(UserEmail.user_id).where(UserEmail.email == EMAIL)).one()
    token = register_module._create_email_verification_token(user_id, EMAIL)

    assert client.get(f"{AUTH}/verify", params={"token": token}).status_code == 200
    assert _login(client).status_code == 200
