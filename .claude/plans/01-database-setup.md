# Plan: 01 — Database Setup

## Context
`database/db.py` is an empty stub (comments only) and `app.py` has no DB wiring. Spec `.claude/specs/01-database-setup.md` asks for a SQLite data layer that later steps (auth, profile, expenses) will build on. No new routes, no new packages (`sqlite3` + `werkzeug.security`, werkzeug 3.1.6 already in requirements.txt).

## Files to change
- `database/db.py` — implement `get_db()`, `init_db()`, `seed_db()`
- `app.py` — import the three functions, run init + seed at startup

No files created. `spendly.db` is used as the filename and is tracked in git (not ignored).

## `database/db.py`
- `DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spendly.db")` (project root, independent of cwd).
- `get_db()`: `sqlite3.connect(DB_PATH)`, `row_factory = sqlite3.Row`, `execute("PRAGMA foreign_keys = ON")`, return conn.
- `init_db()`: one connection, `executescript` with two `CREATE TABLE IF NOT EXISTS`:
  - `users`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `name TEXT NOT NULL`, `email TEXT NOT NULL UNIQUE`, `password_hash TEXT NOT NULL`, `created_at TEXT DEFAULT (datetime('now'))`
  - `expenses`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `user_id INTEGER NOT NULL REFERENCES users(id)`, `amount REAL NOT NULL`, `category TEXT NOT NULL`, `date TEXT NOT NULL`, `description TEXT`, `created_at TEXT DEFAULT (datetime('now'))`
  - commit, close (use `try/finally`).
- `seed_db()`: `SELECT COUNT(*) FROM users`; if > 0, close and return. Otherwise insert the demo user (`Demo User`, `demo@spendly.com`, `generate_password_hash("demo123")`), take `cursor.lastrowid`, then `executemany` 8 expenses with `?` placeholders.
  - Categories (exact list): Food, Transport, Bills, Health, Entertainment, Shopping, Other. 8 rows = one per category plus a second Food.
  - Dates: `date.today().replace(day=d).isoformat()` with d between 1 and 28 (safe for every month, always `YYYY-MM-DD`), spread across the month.
  - Amounts as floats (e.g. 12.50, 45.00, 120.00).
  - Single commit at the end so seeding is all-or-nothing.
- All SQL parameterized; no string formatting in queries. No ORM.

## `app.py`
- Add `from database.db import get_db, init_db, seed_db` (`get_db` imported per spec, used by later steps).
- After `app = Flask(__name__)`:
  ```python
  with app.app_context():
      init_db()
      seed_db()
  ```
- Routes untouched. This runs at import time, so the DB exists before any request (and under pytest-flask).

## Verification
1. Delete `spendly.db` if present, run `venv\Scripts\python -c "import app"` → file is created, no errors.
2. Inspect with a short `sqlite3` script: both tables exist; 1 user whose `password_hash` is not plaintext and passes `check_password_hash(..., "demo123")`; 8 expenses, all 7 categories present, dates match `YYYY-MM-DD` in the current month.
3. Run `init_db(); seed_db()` again → counts stay at 1 user / 8 expenses.
4. Constraints: inserting a duplicate email raises `sqlite3.IntegrityError`; inserting an expense with `user_id=999` raises `IntegrityError` (foreign keys on); `PRAGMA foreign_keys` returns 1 on a `get_db()` connection.
5. Start `python app.py` (port 5001) and load `/`, `/login`, `/register` → 200.

## Note on plan location
The user asked for this plan at `.claude/plans/01-database-setup.md` in the repo. Plan mode only permits writing this file, so after approval copy it there (that folder is gitignored).
