from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

from app.api.routes.auth import (
    RESET_TOKEN_TTL,
    VERIFY_TOKEN_TTL,
    create_auth_token,
)
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
)
from app.models.auth_token import (
    AuthToken,
    EMAIL_VERIFY,
    PASSWORD_RESET,
)
from app.models.user import User

REGISTER_PAYLOAD = {
    "email": "security@example.com",
    "password": "password123",
}


def _find_user(db_session, email: str) -> User:
    user = db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    return user


def _issue_token(
    db_session,
    email: str,
    purpose: str,
    ttl: timedelta,
    dev_token: str | None,
) -> str:
    """SMTP yoksa endpoint dev_token döner; varsa token doğrudan üretilir."""

    if dev_token:
        return dev_token

    db_session.expire_all()
    user = _find_user(db_session, email)

    raw_token = create_auth_token(db_session, user, purpose, ttl)
    db_session.commit()

    return raw_token


def _register_and_login(client):
    register_response = client.post(
        "/api/auth/register",
        json=REGISTER_PAYLOAD,
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/auth/login",
        json=REGISTER_PAYLOAD,
    )
    assert login_response.status_code == 200

    return register_response.json(), login_response.json()


def test_register_sets_email_verified_false(client):
    body, tokens = _register_and_login(client)

    assert body["email"] == REGISTER_PAYLOAD["email"]
    assert body["email_verified"] is False
    assert tokens["access_token"]
    assert tokens["refresh_token"]


def test_forgot_password_is_generic_for_unknown_email(client, user):
    response = client.post(
        "/api/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["message"]
    assert body["dev_token"] is None


def test_forgot_password_creates_hashed_single_use_token(
    client,
    db_session,
    user,
):
    response = client.post(
        "/api/auth/forgot-password",
        json={"email": user.email},
    )

    assert response.status_code == 200

    body = response.json()
    assert body["message"]

    raw_token = _issue_token(
        db_session,
        user.email,
        PASSWORD_RESET,
        RESET_TOKEN_TTL,
        body["dev_token"],
    )

    db_session.expire_all()
    stored = db_session.scalar(
        select(AuthToken).where(AuthToken.purpose == PASSWORD_RESET)
    )

    assert stored is not None
    assert stored.token_hash != raw_token
    assert len(stored.token_hash) == 64
    assert stored.used_at is None


def test_reset_password_updates_password_and_invalidates_sessions(
    client,
    db_session,
    user,
):
    login_response = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "password123"},
    )
    assert login_response.status_code == 200
    old_tokens = login_response.json()

    forgot_response = client.post(
        "/api/auth/forgot-password",
        json={"email": user.email},
    )
    assert forgot_response.status_code == 200

    raw_token = _issue_token(
        db_session,
        user.email,
        PASSWORD_RESET,
        RESET_TOKEN_TTL,
        forgot_response.json()["dev_token"],
    )

    reset_response = client.post(
        "/api/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "new-password-456",
        },
    )

    assert reset_response.status_code == 200

    old_me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {old_tokens['access_token']}"},
    )
    assert old_me.status_code == 401

    old_refresh = client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_tokens["refresh_token"]},
    )
    assert old_refresh.status_code == 401

    old_login = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "password123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "new-password-456"},
    )
    assert new_login.status_code == 200

    new_me = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {new_login.json()['access_token']}"
        },
    )
    assert new_me.status_code == 200

    reuse_response = client.post(
        "/api/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "another-password-789",
        },
    )
    assert reuse_response.status_code == 400


def test_reset_password_rejects_invalid_token(client):
    response = client.post(
        "/api/auth/reset-password",
        json={"token": "not-a-real-token", "new_password": "password123"},
    )

    assert response.status_code == 400


def test_verify_email_marks_user_verified(client, db_session):
    _, tokens = _register_and_login(client)

    resend_response = client.post(
        "/api/auth/resend-verification",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert resend_response.status_code == 200

    raw_token = _issue_token(
        db_session,
        REGISTER_PAYLOAD["email"],
        EMAIL_VERIFY,
        VERIFY_TOKEN_TTL,
        resend_response.json()["dev_token"],
    )

    verify_response = client.post(
        "/api/auth/verify-email",
        json={"token": raw_token},
    )
    assert verify_response.status_code == 200

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["email_verified"] is True

    reuse_response = client.post(
        "/api/auth/verify-email",
        json={"token": raw_token},
    )
    assert reuse_response.status_code == 400


def test_resend_verification_requires_auth(client):
    response = client.post("/api/auth/resend-verification")

    assert response.status_code in (401, 403)


def test_logout_all_invalidates_old_tokens(client, user):
    login_response = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "password123"},
    )
    tokens = login_response.json()

    logout_response = client.post(
        "/api/auth/logout-all",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert logout_response.status_code == 200

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_response.status_code == 401

    refresh_response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_response.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "password123"},
    )
    assert new_login.status_code == 200

    new_me = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {new_login.json()['access_token']}"
        },
    )
    assert new_me.status_code == 200


def test_legacy_token_without_ver_still_works(client, user):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    legacy_token = jwt.encode(
        payload,
        settings.secret_key,
        algorithm=settings.algorithm,
    )

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {legacy_token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == user.email


def test_refresh_and_access_tokens_include_version(user):
    access_payload = jwt.decode(
        create_access_token(str(user.id), user.token_version),
        settings.secret_key,
        algorithms=[settings.algorithm],
    )
    refresh_payload = jwt.decode(
        create_refresh_token(str(user.id), user.token_version),
        settings.secret_key,
        algorithms=[settings.algorithm],
    )

    assert access_payload["ver"] == user.token_version
    assert refresh_payload["ver"] == user.token_version
