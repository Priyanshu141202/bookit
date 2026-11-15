from tests.helpers import login


def signup(client, **over):
    body = {"business_name": "Glow Salon", "slug": "glow-salon", "timezone": "Asia/Kolkata",
            "owner_name": "Asha", "email": "asha@glow.io", "password": "password123"}
    body.update(over)
    return client.post("/api/v1/auth/signup-business", json=body)


def test_signup_login_and_me(client):
    r = signup(client)
    assert r.status_code == 201
    headers = login(client, "asha@glow.io")
    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["role"] == "owner" and me["business_slug"] == "glow-salon"


def test_duplicate_slug_and_email_rejected(client):
    assert signup(client).status_code == 201
    assert signup(client, email="other@glow.io").status_code == 409
    assert signup(client, slug="other-slug").status_code == 409


def test_wrong_password_rejected(client):
    signup(client)
    r = client.post("/api/v1/auth/login", data={"username": "asha@glow.io", "password": "nope-nope"})
    assert r.status_code == 401


def test_protected_route_needs_token(client):
    assert client.get("/api/v1/services").status_code == 401


def test_customer_cannot_create_service(client):
    signup(client)
    c = client.post("/api/v1/auth/signup-customer", json={
        "business_slug": "glow-salon", "full_name": "Ravi", "email": "ravi@mail.io", "password": "password123"})
    assert c.status_code == 201
    headers = {"Authorization": f"Bearer {c.json()['access_token']}"}
    r = client.post("/api/v1/services", headers=headers,
                    json={"name": "Cut", "duration_minutes": 30, "price_cents": 100})
    assert r.status_code == 403


def test_tenant_isolation(client):
    signup(client)
    signup(client, business_name="City Clinic", slug="city-clinic", email="doc@city.io")
    h1 = login(client, "asha@glow.io")
    h2 = login(client, "doc@city.io")
    sid = client.post("/api/v1/services", headers=h1,
                      json={"name": "Cut", "duration_minutes": 30, "price_cents": 100}).json()["id"]
    assert client.get("/api/v1/services", headers=h2).json() == []
    assert client.patch(f"/api/v1/services/{sid}", headers=h2, json={"name": "Hack"}).status_code == 404
