# Plan: Login and Logout (Step 03)

Spec: `.claude/specs/03-login-and-logout.md`

## Context
Registration (Step 02) creates users but nobody can sign in. In the current tree (clean apart from the untracked spec), `login()` is a GET-only stub that renders `login.html`, and `logout()` returns the raw string "Logout — coming in Step 3". This step adds session-based sign-in and sign-out. After this step the app can tell guests from logged-in users. That is the prerequisite for the expense features.

This plan is written from the spec alone against the current tree. An earlier implementation was reverted, so nothing from it is assumed to exist.

## Existing code to reuse
- `database/db.py`: `get_db()` (Row factory, FK pragma on) and `create_user()`, which is the pattern for a helper (open connection, parameterised query, close in `finally`).
- `app.py`: `register()` is the pattern for the GET/POST split, `abort(405)`, `flash(msg, "error")` plus re-render, and email normalisation (`strip().lower()`). `app.secret_key` is already set, so `session` works with no config change.
- `templates/login.html`: already has the flash loop, a `POST` form to `url_for('login')` with `email` and `password` inputs, and a `url_for('register')` link. No new CSS is needed.

## Steps

### 1. `database/db.py` — add `get_user_by_email(email)`
- Run `SELECT id, name, email, password_hash FROM users WHERE email = ?` with `(email,)` through `get_db()`.
- Return `fetchone()`, which is a `Row` or `None`.
- Close the connection in `finally`.

### 2. `app.py` — imports
- Add `session` to the `flask` import.
- Add `from werkzeug.security import check_password_hash`.
- Add `get_user_by_email` to the `database.db` import.

### 3. `app.py` — `login()`
- Route becomes `methods=["GET", "POST"]`.
- GET: render `login.html`.
- Any other method: `abort(405)`, as `register()` does.
- POST:
  - Read `email` (`strip().lower()`) and `password` from the form.
  - Call `get_user_by_email(email)`.
  - If the user is `None` or `check_password_hash(user["password_hash"], password)` is false, flash "Invalid email or password." (category `error`) and re-render `login.html` with `email=email`. This is one generic message for every failure, including empty fields.
  - On success, call `session.clear()`, set `session["user_id"] = user["id"]` (an integer), and redirect to `url_for("landing")`.
- The route contains no SQL.

### 4. `app.py` — `logout()`
- Body: `session.clear()`, then `redirect(url_for("landing"))`.
- No flash. The landing page does not render flashed messages, so the message would otherwise appear later on the login or register page.
- Move or relabel the "Placeholder routes" comment so `logout` is no longer under it. `/profile` and the expense routes stay stubs.

### 5. `templates/login.html`
- The form, the flash display and the register link already satisfy the spec.
- One small change: add `value="{{ email or '' }}"` to the email input so a failed attempt keeps the email. The password input stays empty.

### 6. `CLAUDE.md` routes table
- `/login`: "GET/POST — renders `login.html`, signs the user in, redirects to `/`".
- `/logout`: "Implemented — clears session, redirects to `/`".

### 7. Tests (optional — see open decision)
Create `tests/test_login.py` following `tests/test_registration.py`: a throwaway DB fixture via `monkeypatch` on `DB_PATH`, and a user made with `create_user`. Cover:
- GET `/login` shows the email and password fields.
- Valid login gives a 302 to `/` and sets `session["user_id"]`.
- Email is normalised (case and whitespace).
- A wrong password and an unknown email both show "Invalid email or password." and set no session.
- A failed post keeps the email and never echoes the password.
- `/logout` gives a 302 to `/` and removes `user_id`. It also works with no session.

## Open decision
The spec says "No new files", and the test file would be one. I recommend keeping it. It is the only automated check of the definition of done, and `test_registration.py` sets the precedent. If you want to follow the spec strictly, skip step 7.

## Out of scope
- No `/profile`, no login-required decorator, no dashboard, no navbar change, and no new routes.
- No new packages, schema changes, or CSS.

## Verification
Use the project venv. Plain `python` on this machine has no pytest.
1. `venv\Scripts\python.exe app.py` (port 5001). `GET /login` shows the email and password fields.
2. Sign in as `demo@spendly.com` / `demo123`. The response is a redirect to `/`, and `session["user_id"]` is set (check with the test client's `session_transaction`).
3. A wrong password and an unregistered email both stay on `/login` with "Invalid email or password.".
4. `GET /logout` redirects to `/`, and `session["user_id"]` is gone afterwards.
5. `/logout` no longer returns the stub string.
6. `venv\Scripts\python.exe -m pytest` passes, including the existing registration tests.
