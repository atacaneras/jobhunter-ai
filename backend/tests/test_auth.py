from app.core.security import create_access_token, create_refresh_token


def test_register_login_and_me(client):
    register_response = client.post(
        "/api/auth/register",
        json={"email": "new@example.com", "password": "password123"},
    )

    assert register_response.status_code == 201
    assert register_response.json()["is_admin"] is False

    duplicate_response = client.post(
        "/api/auth/register",
        json={"email": "new@example.com", "password": "password123"},
    )

    assert duplicate_response.status_code == 409

    login_response = client.post(
        "/api/auth/login",
        json={"email": "new@example.com", "password": "password123"},
    )

    assert login_response.status_code == 200
    tokens = login_response.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )

    assert me_response.status_code == 200
    assert me_response.json()["email"] == "new@example.com"


def test_login_rejects_wrong_password(client, user):
    response = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "wrong-password"},
    )

    assert response.status_code == 401


def test_me_requires_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code in (401, 403)


def test_refresh_token_cannot_be_used_as_access_token(client, user):
    refresh_token = create_refresh_token(str(user.id))

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )

    assert response.status_code == 401


def test_admin_endpoint_rejects_regular_user(client, auth_headers):
    response = client.get("/api/admin/sources", headers=auth_headers)

    assert response.status_code == 403


def test_admin_endpoint_rejects_missing_token(client):
    response = client.get("/api/admin/sources")

    assert response.status_code in (401, 403)


def test_access_token_subject_is_user_id(user):
    from app.core.security import decode_token

    payload = decode_token(create_access_token(str(user.id)))

    assert payload["sub"] == str(user.id)
    assert payload["type"] == "access"

def test_refresh_returns_new_tokens(client, user):
    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": create_refresh_token(str(user.id))},
    )

    assert response.status_code == 200

    tokens = response.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )

    assert me_response.status_code == 200
    assert me_response.json()["email"] == user.email


def test_refresh_rejects_access_token(client, user):
    response = client.post(
        "/api/auth/refresh",
        json={
            "refresh_token": create_access_token(str(user.id)),
        },
    )

    assert response.status_code == 401
