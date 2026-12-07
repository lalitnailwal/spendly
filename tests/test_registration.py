import sys
from pathlib import Path

import pytest
from werkzeug.security import check_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db as db_module  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Test client backed by a throwaway database, never the real spendly.db."""
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()

    import app as app_module

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


VALID = {
    "name": "Asha Rao",
    "email": "asha@example.com",
    "password": "password123",
    "confirm_password": "password123",
}


def count_users():
    conn = db_module.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


def test_get_register_renders_form(client):
    resp = client.get("/register")
    assert resp.status_code == 200
    assert b'name="confirm_password"' in resp.data


def test_valid_post_creates_user_and_redirects(client):
    resp = client.post("/register", data=VALID)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    assert count_users() == 1


def test_password_is_hashed(client):
    client.post("/register", data=VALID)
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", (VALID["email"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["password_hash"] != VALID["password"]
    assert check_password_hash(row["password_hash"], VALID["password"])


def test_mismatched_passwords(client):
    resp = client.post("/register", data={**VALID, "confirm_password": "different1"})
    assert resp.status_code == 200
    assert b"Passwords do not match." in resp.data
    assert count_users() == 0


def test_duplicate_email_case_insensitive(client):
    client.post("/register", data=VALID)
    resp = client.post("/register", data={**VALID, "email": "ASHA@Example.com"})
    assert resp.status_code == 200
    assert b"Email already registered." in resp.data
    assert count_users() == 1


def test_empty_field(client):
    resp = client.post("/register", data={**VALID, "name": "   "})
    assert resp.status_code == 200
    assert b"All fields are required." in resp.data
    assert count_users() == 0


def test_short_password(client):
    resp = client.post(
        "/register", data={**VALID, "password": "short", "confirm_password": "short"}
    )
    assert resp.status_code == 200
    assert b"at least 8 characters" in resp.data
    assert count_users() == 0


def test_failed_post_refills_name_and_email_not_password(client):
    resp = client.post("/register", data={**VALID, "confirm_password": "nope12345"})
    assert b'value="Asha Rao"' in resp.data
    assert b'value="asha@example.com"' in resp.data
    assert VALID["password"].encode() not in resp.data


def test_success_message_shown_on_login(client):
    resp = client.post("/register", data=VALID, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Account created. Please sign in." in resp.data
    again = client.get("/login")
    assert b"Account created." not in again.data
