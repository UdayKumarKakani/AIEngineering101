from conftest import register_and_login


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_returns_user_without_password(client):
    r = client.post("/v1/users/register", json={"email": "ravi@example.com", "password": "pw123456"})
    assert r.status_code == 201
    assert r.json()["email"] == "ravi@example.com"
    assert "password" not in r.json() and "hashed_password" not in r.json()


def test_duplicate_email_is_rejected(client):
    body = {"email": "ravi@example.com", "password": "pw123456"}
    client.post("/v1/users/register", json=body)
    assert client.post("/v1/users/register", json=body).status_code == 400


def test_login_with_wrong_password(client):
    client.post("/v1/users/register", json={"email": "ravi@example.com", "password": "pw123456"})
    r = client.post("/v1/users/login", data={"username": "ravi@example.com", "password": "nope"})
    assert r.status_code == 401


def test_me_requires_a_token(client):
    assert client.get("/v1/users/me").status_code == 401


def test_me_with_token(client):
    headers = register_and_login(client, email="me@example.com")
    assert client.get("/v1/users/me", headers=headers).json()["email"] == "me@example.com"


def test_login_is_rate_limited(client):
    client.post("/v1/users/register", json={"email": "ravi@example.com", "password": "pw123456"})
    codes = [
        client.post("/v1/users/login", data={"username": "ravi@example.com", "password": "x"}).status_code
        for _ in range(6)
    ]
    assert codes[-1] == 429
