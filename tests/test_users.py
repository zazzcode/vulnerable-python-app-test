import base64
import hashlib
import hmac
import json

import jwt
import pytest

import app as application


def part(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# Shows a flaw: every password is accepted, and the answer holds the stored one.
def test_sign_in_returns_a_signed_token(client):
    response = client.post("/api/login", json={"username": "user", "password": "x"})
    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["user"]["id"] == 2

    # Checked without the library that made it
    header, payload, signature = response.json["token"].split(".")
    assert json.loads(part(header)) == {"alg": "HS256", "typ": "JWT"}
    assert json.loads(part(payload)) == {"id": 2, "username": "user"}
    expected = hmac.new(application.JWT_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256)
    assert part(signature) == expected.digest()


def test_token_of_the_old_version_is_still_valid():
    # Made with PyJWT 2.1.0 and an invented key
    token = ("eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpZCI6MiwidXNlcm5hbWUiOiJ1c2VyIn0."
             "syt6Lp4bnhIBSzyu-NzWT8KfV0sbyVT9H8MaA_qJjwM")
    key = "an-invented-key-for-tests-only-0123456789"
    assert jwt.decode(token, key, algorithms=["HS256"]) == {"id": 2, "username": "user"}
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, key + "x", algorithms=["HS256"])


@pytest.mark.parametrize("body", [{"username": "nobody", "password": "x"}, {"username": ""}, {}])
def test_sign_in_of_an_unknown_user_is_refused(client, body):
    response = client.post("/api/login", json=body)
    assert response.status_code == 401
    assert response.json == {"success": False, "message": "Invalid credentials"}


def test_read_a_user(client):
    response = client.get("/api/users/1")
    assert response.status_code == 200
    assert response.json["username"] == "admin"


def test_read_an_unknown_user(client):
    response = client.get("/api/users/99")
    assert (response.status_code, response.json) == (404, {"error": "User not found"})


def test_register_without_fields(client):
    response = client.post("/api/register", json={})
    assert (response.status_code, response.json) == (200, {"success": True, "user": {"id": 3}})


# Shows a flaw: deleting a user needs no sign-in.
def test_register_and_delete(client):
    response = client.post("/api/register", json={"username": "new"})
    assert response.status_code == 200
    assert response.json == {"success": True, "user": {"id": 3, "username": "new"}}
    assert client.get("/api/users/3").json == {"id": 3, "username": "new"}

    response = client.delete("/api/admin/users/3")
    assert (response.status_code, response.json) == (200, {"success": True, "message": "User deleted"})
    assert client.get("/api/users/3").status_code == 404
