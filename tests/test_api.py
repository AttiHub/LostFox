import pytest
import json
from unittest.mock import patch, MagicMock
from src.app import create_app
from config.database import db


@pytest.fixture
def app():
    test_config = {
        "TESTING": True,
        "DATABASE_URI": "sqlite:///:memory:",
        "SECRET_KEY": "test-key-not-for-prod",
    }
    app = create_app(test_config)
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    from src.models.user import User
    from src.auth.tokens import generate_access_token
    from config.database import db as _db

    user = User(
        username="testadmin",
        email="admin@test.com",
        display_name="Test Admin",
        role="admin",
    )
    user.set_password("TestPass123!")
    _db.session.add(user)
    _db.session.commit()

    token = generate_access_token(user.id, user.role)
    return {"Authorization": "Bearer %s" % token, "Content-Type": "application/json"}


class TestHealthCheck:
    def test_health_returns_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "ok"
        assert "version" in data


class TestAuthLogin:
    def test_login_missing_fields(self, client):
        resp = client.post("/api/auth/login",
                          data=json.dumps({}),
                          content_type="application/json")
        assert resp.status_code == 400

    def test_login_invalid_credentials(self, client):
        resp = client.post("/api/auth/login",
                          data=json.dumps({"username": "nobody", "password": "wrong"}),
                          content_type="application/json")
        assert resp.status_code == 401

    def test_login_success(self, client, app):
        from src.models.user import User
        with app.app_context():
            user = User(username="logintest", email="login@test.com", role="viewer")
            user.set_password("SecurePass1!")
            db.session.add(user)
            db.session.commit()

        resp = client.post("/api/auth/login",
                          data=json.dumps({"username": "logintest", "password": "SecurePass1!"}),
                          content_type="application/json")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "access_token" in data
        assert "refresh_token" in data

    def test_account_lockout_after_failures(self, client, app):
        from src.models.user import User
        with app.app_context():
            user = User(username="lockme", email="lock@test.com", role="viewer")
            user.set_password("RealPass!")
            db.session.add(user)
            db.session.commit()

        for _ in range(5):
            client.post("/api/auth/login",
                       data=json.dumps({"username": "lockme", "password": "wrong"}),
                       content_type="application/json")

        resp = client.post("/api/auth/login",
                          data=json.dumps({"username": "lockme", "password": "RealPass!"}),
                          content_type="application/json")
        assert resp.status_code == 423


class TestAssets:
    def test_list_assets_requires_auth(self, client):
        resp = client.get("/api/assets/")
        assert resp.status_code == 401

    def test_list_assets_authenticated(self, client, auth_headers):
        resp = client.get("/api/assets/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "items" in data
        assert "total" in data

    def test_create_asset(self, client, auth_headers):
        asset_data = {
            "asset_id": "WS-00001",
            "hostname": "dev-ws-001.internal",
            "ip_address": "10.200.3.100",
            "os_type": "Windows",
            "asset_type": "workstation",
        }
        resp = client.post("/api/assets/",
                          headers=auth_headers,
                          data=json.dumps(asset_data))
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["asset_id"] == "WS-00001"

    def test_create_asset_duplicate(self, client, auth_headers):
        asset_data = {"asset_id": "WS-DUP-01", "hostname": "dup-test"}
        client.post("/api/assets/", headers=auth_headers, data=json.dumps(asset_data))
        resp = client.post("/api/assets/", headers=auth_headers, data=json.dumps(asset_data))
        assert resp.status_code == 409


class TestTickets:
    def test_create_ticket(self, client, auth_headers):
        ticket_data = {
            "title": "Test vulnerability found",
            "description": "Found XSS in login page",
            "severity": "high",
            "category": "vulnerability",
        }
        resp = client.post("/api/tickets/",
                          headers=auth_headers,
                          data=json.dumps(ticket_data))
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["title"] == "Test vulnerability found"
        assert data["ticket_id"].startswith("TKT-")

    def test_list_tickets_with_filters(self, client, auth_headers):
        ticket_data = {
            "title": "Critical finding",
            "severity": "critical",
            "status": "open",
        }
        client.post("/api/tickets/", headers=auth_headers, data=json.dumps(ticket_data))

        resp = client.get("/api/tickets/?severity=critical&status=open", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total"] >= 1


class TestUsers:
    def test_list_users(self, client, auth_headers):
        resp = client.get("/api/users/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "items" in data

    def test_create_user(self, client, auth_headers):
        user_data = {
            "username": "newuser",
            "email": "new@test.com",
            "password": "StrongPass!23",
            "role": "viewer",
        }
        resp = client.post("/api/users/",
                          headers=auth_headers,
                          data=json.dumps(user_data))
        assert resp.status_code == 201


class TestReports:
    def test_summary_report(self, client, auth_headers):
        resp = client.get("/api/reports/summary", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "assets" in data
        assert "tickets" in data

    def test_severity_breakdown(self, client, auth_headers):
        resp = client.get("/api/reports/tickets/by-severity", headers=auth_headers)
        assert resp.status_code == 200
