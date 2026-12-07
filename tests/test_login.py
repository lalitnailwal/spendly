import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db as db_module  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Test client backed by a throwaway database, never the real spendly.db."""
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    db_module.create_user("Asha Rao", "asha@example.com", "password123")

    import app as app_module

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


CREDS = {"email": "asha@example.com", "password": "password123"}


def test_get_login_renders_form(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert b'name="email"' in resp.data
    assert b'name="password"' in resp.data


def test_valid_login_sets_session_and_redirects_to_landing(client):
    resp = client.post("/login", data=CREDS)
    assert resp.status_code == 302
    assert resp.headers["Location"] in ("/", "http://localhost/")
    with client.session_transaction() as sess:
        assert sess["user_id"] == 1


def test_email_is_normalised(client):
    resp = client.post("/login", data={**CREDS, "email": "  ASHA@Example.com "})
    assert resp.status_code == 302


def test_wrong_password(client):
    resp = client.post("/login", data={**CREDS, "password": "wrongpass1"})
    assert resp.status_code == 200
    assert b"Invalid email or password." in resp.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_unknown_email_same_message(client):
    resp = client.post("/login", data={**CREDS, "email": "nobody@example.com"})
    assert resp.status_code == 200
    assert b"Invalid email or password." in resp.data


def test_empty_fields_get_generic_error(client):
    resp = client.post("/login", data={"email": "", "password": ""})
    assert resp.status_code == 200
    assert b"Invalid email or password." in resp.data


def test_failed_post_refills_email_not_password(client):
    resp = client.post("/login", data={**CREDS, "password": "wrongpass1"})
    assert b'value="asha@example.com"' in resp.data
    assert b"wrongpass1" not in resp.data


def test_logout_clears_session_and_redirects_to_landing(client):
    client.post("/login", data=CREDS)
    resp = client.get("/logout")
    assert resp.status_code == 302
    assert resp.headers["Location"] in ("/", "http://localhost/")
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_logout_without_session(client):
    resp = client.get("/logout")
    assert resp.status_code == 302


def test_navbar_reflects_login_state(client):
    assert b"Sign out" not in client.get("/").data
    client.post("/login", data=CREDS)
    resp = client.get("/")
    assert b"Sign out" in resp.data
    assert b"Get started" not in resp.data
    client.get("/logout")
    assert b"Sign out" not in client.get("/").data


@pytest.mark.parametrize("path", ["/login", "/register"])
def test_auth_pages_redirect_when_logged_in(client, path):
    client.post("/login", data=CREDS)
    for resp in (client.get(path), client.post(path, data={})):
        assert resp.status_code == 302
        assert resp.headers["Location"] in ("/", "http://localhost/")


@pytest.mark.parametrize("path", ["/login", "/register"])
def test_auth_pages_open_again_after_logout(client, path):
    client.post("/login", data=CREDS)
    client.get("/logout")
    assert client.get(path).status_code == 200
