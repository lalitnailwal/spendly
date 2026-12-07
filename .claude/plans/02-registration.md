# Implementation Plan: Registration (Step 02)

Source spec: `.claude/specs/02-registration.md`

No code is written in this plan. Each step says what to do, where, and how to check it.

---

## 1. Current state (verified)

| Area | Finding |
| --- | --- |
| `app.py` | `register()` is GET-only and returns `render_template("register.html")`. Imports only `Flask, render_template` and `get_db, init_db, seed_db`. No `secret_key`. |
| `database/db.py` | Has `get_db()`, `init_db()`, `seed_db()`. Already imports `sqlite3` and `generate_password_hash`. No user helpers. |
| `templates/register.html` | Form posts to hardcoded `/register`. Has `name`, `email`, `password` inputs. **No `confirm_password` field.** Already renders `{{ error }}` in `.auth-error`. |
| `templates/login.html` | Renders only `{{ error }}`. **Does not render flashed messages.** Form action is also hardcoded `/login`. |
| `static/css/style.css` | `.auth-error` exists (line ~413). **No success/flash style exists.** Palette variables are available (`--accent`, `--accent-light`, `--danger`, ...). |
| `tests/` | Does not exist. `pytest` and `pytest-flask` are already in `requirements.txt`. |
| DB | `spendly.db` already holds the demo user plus seeded users and expenses, so test runs must not rely on an empty table. |

## 2. Gaps and decisions to settle before coding

1. **Flashed success message has nowhere to show.** The spec flashes a success message and redirects to `/login`, but `login.html` only prints `error`, and the spec's "Files to change" omits it. Decision: add a flashed-message block to `login.html` (small, in scope because the spec's own behaviour needs it). Treat this as an addition to the spec's file list.
2. **No success style.** A new style is needed for the success message. Decision: put it in `static/css/style.css` next to `.auth-error`, built only from existing CSS variables (`--accent-light` background, `--accent` text/border). No hex values.
3. **Where errors are shown.** The spec says to re-render with a *flashed* error and not redirect, while the template already supports an `error` variable. Decision: follow the spec and use `flash()` for both errors and success, using flash categories (`error` / `success`) so each template can style them. Then remove or leave unused the `{% if error %}` block in `register.html`: pick one mechanism and keep it consistent; do not render the same message twice.
4. **`abort(405)` rule.** Flask already returns 405 for methods not listed in `methods=[...]`. Decision: declare `methods=["GET", "POST"]` and do not add manual method branching beyond `request.method == "POST"`. If an `else` fallthrough exists, it calls `abort(405)` per spec, but it should be unreachable.
5. **Email normalisation.** The spec is silent. Decision: strip whitespace and lowercase the email before checking and storing, so `A@x.com` and `a@x.com` count as the same account. Strip `name` too. Never strip or alter the password.
6. **Password length.** The register placeholder says "Min. 8 characters" but the spec does not validate length. Decision: add a server-side minimum of 8 characters so the page does not promise a rule the server ignores. Flag this to the user as a small addition beyond the spec.
7. **`secret_key`.** Required for `flash()`. Decision: set a hardcoded dev string in `app.py` as the spec says, and note it must move to an environment variable before any real deployment.
8. **Autocommit and connection handling.** `create_user()` must commit and always close its connection, matching the `try/finally` pattern in `init_db()` / `seed_db()`.

## 3. Implementation steps (in order)

### Step A — DB helper in `database/db.py`

- Add `create_user(name, email, password)` below `seed_db()`.
- Behaviour:
  1. Open a connection with `get_db()`.
  2. Hash `password` with `generate_password_hash` (already imported).
  3. Insert into `users (name, email, password_hash)` with `?` placeholders only.
  4. Commit, capture `lastrowid`, return it.
  5. Close the connection in `finally`.
- Do not catch `sqlite3.IntegrityError` inside the helper. Let it propagate so the route can turn it into the "already registered" message.
- Do not touch schema, `init_db()` or `seed_db()`.
- **Check:** from a Python shell with the venv, create a throwaway user, confirm the returned id, confirm a second call with the same email raises `IntegrityError`, then delete the throwaway row.

### Step B — Route in `app.py`

- Extend imports: `request`, `redirect`, `url_for`, `flash`, `abort` from Flask; `sqlite3`; `create_user` from `database.db`.
- Set `app.secret_key` right after creating the app (dev string, with a short comment that it is dev-only).
- Change the `register` decorator to accept `GET` and `POST`.
- GET path: render `register.html` as it does today.
- POST path, in this order:
  1. Read `name`, `email`, `password`, `confirm_password` from `request.form`; strip name and email; lowercase email.
  2. If any field is empty, flash an error ("All fields are required."), re-render the form with status 200.
  3. If the password is shorter than 8 characters, flash an error, re-render.
  4. If `password != confirm_password`, flash "Passwords do not match.", re-render.
  5. Call `create_user(...)` inside `try/except sqlite3.IntegrityError`; on that exception flash "Email already registered.", re-render.
  6. On success flash a success message ("Account created. Please sign in."), `redirect(url_for("login"))`.
- On every re-render, pass back the submitted `name` and `email` so the form can refill them. Never pass the password back.
- Keep the route thin (CLAUDE.md: one responsibility): no SQL in the route; validation stays as simple conditionals.
- Leave every other route, including the stub routes and the port, untouched.

### Step C — `templates/register.html`

- Change the form to `method="post"` with `action` generated by `url_for('register')`.
- Add the `confirm_password` field after `password`, same `form-group` / `form-input` markup and an appropriate label and placeholder ("Re-enter your password").
- Refill `name` and `email` from the values the route passes back; leave both password fields empty.
- Replace the `{% if error %}` block with a loop over flashed messages (with categories), rendered with the existing `.auth-error` class for errors. Keep all other markup and styling unchanged.
- Keep `extends "base.html"`.

### Step D — `templates/login.html`

- Add a flashed-messages block in the same place as the existing `error` block, rendering `success` messages with the new success class and `error` messages with `.auth-error`.
- While editing this file, change the hardcoded `action="/login"` to `url_for('login')` (CLAUDE.md rule). Do not implement any login behaviour; the route stays GET-only for this step.

### Step E — `static/css/style.css`

- Add one success-message style beside `.auth-error`, mirroring its spacing, radius and typography, but using `--accent-light` for the background and `--accent` for the text and border.
- No hardcoded hex values, no inline styles in templates.

### Step F — Tests in `tests/test_registration.py` (new)

The spec's definition of done is manually verifiable, but a `tests/` folder is part of the project's documented workflow (`pytest`). Add a small test module (flagged as an addition to the spec):

- Use a temporary database, not the real `spendly.db`: point `DB_PATH` at a temp file for the test session and call `init_db()` first, so tests never touch demo data.
- Cases:
  1. GET `/register` returns 200 and contains the form.
  2. Valid POST redirects to `/login` and creates one row.
  3. Stored `password_hash` is not the plaintext and passes `check_password_hash`.
  4. Mismatched passwords: 200, error shown, no row.
  5. Duplicate email (including different capitalisation): 200, "Email already registered", still one row.
  6. Empty field: 200, error shown, no row.
  7. Short password: 200, error shown, no row.
  8. After a failed POST, the name and email fields are refilled and the password is not echoed.
  9. After a successful POST, following the redirect shows the success message on the login page.

## 4. Verification checklist

Automated:
- `pytest tests/test_registration.py` passes.
- `pytest` (full suite) passes.

Manual, against the running app (`python app.py`, port 5001):
- [ ] `GET /register` renders with name, email, password and confirm password
- [ ] Valid submit redirects to `/login` and shows the success message
- [ ] The success message does not reappear on refreshing `/login`
- [ ] Mismatched passwords, empty field, short password, and a duplicate email each re-render with the right message and create no row
- [ ] Name and email stay filled after a failed submit; passwords are empty
- [ ] Inspecting `spendly.db` shows `password_hash` starting with a werkzeug hash prefix, not the plaintext
- [ ] Resubmitting the same valid details never creates a second row
- [ ] No hardcoded URLs in `register.html` or `login.html`; no hex colours added to CSS
- [ ] Other routes (`/`, `/login`, `/terms`, `/privacy`) still load; stub routes unchanged

Clean-up after manual testing: delete any test users created in `spendly.db`, and do not stage `spendly.db` changes unintentionally (it is tracked in git).

## 5. Out of scope

- Login, sessions, logout, profile, and every other stub route
- Email verification, password strength meters, rate limiting, CSRF protection (note: CSRF is a known gap to address in a later step, since the app has no CSRF layer yet)
- Moving `secret_key` to configuration

## 6. Risks

- **`spendly.db` is tracked in git.** Manual testing will modify it. Use the temp DB for tests and clean up manual test rows before committing.
- **Flash messages leaking across pages.** Flashed messages are consumed on the next render; make sure both templates render them, or a message can appear later on an unrelated page.
- **Case-sensitive email uniqueness.** SQLite's `UNIQUE` is case-sensitive by default; normalising in the route (decision 5) is what prevents case-variant duplicates, including for existing seeded users.
- **Spec and plan differences.** Three items go beyond the written spec: flash block in `login.html`, minimum password length, and the tests file. Confirm these with the user before implementing.
