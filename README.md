<p align="center"><img src="docs/votesafe_logo.png" alt="VoteSafe logo" width="160"></p>

# VoteSafe

Secure, anonymous elections for student clubs. **Team 8**, USM: Marcus Watson, Manish Katel, Muhammad Haad Imran, Tobechukwu Ikenwe.

Clubs create elections, pick who may vote, and send every selected member a private link plus a one-time code (like a meeting passcode). The link only works for that member's account and expires the moment they vote. Ballots are encrypted and stored with no link to the voter, and every voter gets a receipt that proves their ballot was counted without revealing their choice.

| Layer | Tech |
|---|---|
| Frontend | React 19 + TypeScript (Vite), plain CSS, no chart library |
| Backend | Python 3.13, Django 5.2, Django REST Framework |
| Database | PostgreSQL via `DATABASE_URL` (SQLite fallback for quick local demos) |
| Security tooling | pytest + pytest-django, Bandit, pip-audit, npm audit |

---

## Screenshots

<p align="center"><img src="docs/screenshots/01_login.png" alt="Sign-in page" width="900"></p>

| Student: open ballots with one-time codes | Student: ranked or single-choice ballot |
|---|---|
| <img src="docs/screenshots/02_student_home.png" alt="Student home" width="440"> | <img src="docs/screenshots/04_vote_ballot.png" alt="Ballot" width="440"> |
| **Receipt shown once, link expires** | **Verify a receipt without revealing the choice** |
| <img src="docs/screenshots/05_vote_receipt.png" alt="Receipt" width="440"> | <img src="docs/screenshots/06_verify_receipt.png" alt="Verify receipt" width="440"> |
| **Club: create an election** | **Club: results, turnout, who voted (never how)** |
| <img src="docs/screenshots/10_club_new_election.png" alt="New election form" width="440"> | <img src="docs/screenshots/14_referendum_pie.png" alt="Referendum results" width="440"> |
| **Live results (bar chart)** | **Admin: users, lockouts and security events** |
| <img src="docs/screenshots/08_results_live_bar.png" alt="Live results" width="440"> | <img src="docs/screenshots/16_admin_overview.png" alt="Admin overview" width="440"> |

### Security protections in action

| Brute force: account locked after 5 failures | XSS payload rendered as plain text |
|---|---|
| <img src="docs/screenshots/15_bruteforce_lockout.png" alt="Lockout" width="440"> | <img src="docs/screenshots/11_xss_rendered_as_text.png" alt="XSS as text" width="440"> |
| **Access control: 403 / 404 from the live API** | **Database: Argon2id hashes, encrypted ballots** |
| <img src="docs/screenshots/access_control_evidence.png" alt="Access control evidence" width="440"> | <img src="docs/screenshots/db_evidence.png" alt="Database evidence" width="440"> |

---

## 1. Run it locally (Windows PowerShell)

Requirements: Python 3.12+ and Node.js 20+.

### Backend (create the virtual environment first)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python scripts\generate_env.py      # writes backend\.env with fresh random secrets
python manage.py migrate
python manage.py seed_demo          # fictional demo accounts + elections
python manage.py runserver 127.0.0.1:8000
```

macOS/Linux: use `source .venv/bin/activate` and forward slashes.

### Frontend (second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. Vite proxies `/api` to Django, so the browser sees one origin and the session and CSRF cookies just work (no CORS needed).

### Production-style run (strict CSP active)

```powershell
cd frontend; npm run build; cd ..\backend; python manage.py runserver 127.0.0.1:8000
```

Django then serves the built app at **http://localhost:8000** with the full `Content-Security-Policy` header. Use this mode for the XSS / CSP demonstration.

### Using PostgreSQL

Set `DATABASE_URL=postgres://votesafe:<password>@localhost:5432/votesafe` in `backend/.env`, then run `python manage.py migrate` and `python manage.py seed_demo` again.

---

## 2. Test accounts (all fictional)

All demo accounts share the password **`EagleVote#2026`**. It is for local testing only.

| Role | E-mail | Notes |
|---|---|---|
| Admin | `admin@usm.edu` | Users, lockouts, audit log |
| Club | `csclub@usm.edu` | Computer Science Club: open plurality election (live results) and approval poll |
| Club | `robotics@usm.edu` | Robotics Society: closed referendum (released) and a ranked-choice draft |
| Student | `alex.rivera@usm.edu` | Member of both clubs, has open ballots |
| Students | `jordan.lee`, `sam.patel`, `taylor.nguyen`, `casey.brooks`, `riley.chen`, `jamie.ward`, `quinn.harper` (all `@usm.edu`) | |

**Sign-up:** the Create account page offers **Student** or **Club** only. Admin accounts can never self-register. Club sign-ups start disabled until an admin approves them on the Users page.

**Your own admin:** `python manage.py create_admin --email you@usm.edu --name "Your Name"` prints a one-time random password (run it again to reset it).

Reset everything: `python manage.py seed_demo --reset` (accounts created with `create_admin` are kept). Clear login lockouts before a live demo: `python manage.py clear_lockouts`.

Invitation e-mails are printed in the Django terminal (console e-mail backend). The same link and code also appear in the student's in-app inbox.

---

## 3. How voting works

1. **Club** creates a draft: type (officer, referendum, poll, award), voting method (single choice, approval, ranked choice/instant runoff, yes/no), options, schedule, **when results are visible** (live, after close, or when the club releases them), **chart type** (bar, column, pie, donut, table), and **which members** may vote.
2. **Publish** sends each selected member a single-use link `…/vote#t=<token>` and an 8-character code.
3. **Student** signs in, opens the link, types the code, votes, and receives a receipt `VS-XXXX-XXXX-XXXX-XXXX`.
4. The link, the code and the inbox copy expire immediately. Five wrong codes lock the invitation. The club can re-send (the old link dies) or revoke it.
5. Results are tallied by decrypting ballots server-side and shown only when the visibility rule allows it, for every role including admins.

---

## 4. Security features and where they live

| Protection | OWASP 2021 | Code |
|---|---|---|
| Login rate limit (10/min/IP), account lockout (5 failures, 15 min), IP lockout (20 failures), audit log of failures | A07 | `backend/apps/accounts/security.py`, `accounts/views.py` (`LoginView`), `config/settings.py` (`DEFAULT_THROTTLE_RATES`) |
| No account enumeration (same response for unknown e-mail, wrong password, wrong role) | A07 | `accounts/views.py` |
| SQL injection: Django ORM only, parameterised queries | A03 | all views; tests in `tests/test_injection_xss.py` |
| XSS: React escaping + strict CSP (`script-src 'self'`, no inline) + security headers | A03 / A05 | `apps/audit/middleware.py`, `config/settings.py` |
| Role-based access control and per-object scoping (another club's election returns 404) | A01 | `accounts/permissions.py`, `elections/views.py` |
| Argon2id password hashing, Django password validators | A02 / A07 | `config/settings.py` (`PASSWORD_HASHERS`) |
| Ballot encryption at rest (Fernet), key kept in env, not in the DB | A02 | `elections/crypto.py` |
| Voter identity separated from ballots (no user FK, no timestamp, random UUID) | A04 | `elections/models.py` (`Ballot`, `Invite`) |
| Single-use invite token + code, stored only as HMAC-SHA256, row-locked transaction prevents double voting | A04 / A07 | `elections/services.py` (`cast_ballot`) |
| Session security: HttpOnly + SameSite cookies, Secure in production, session id rotated on login, 8-hour lifetime | A07 | `config/settings.py`, `LoginView` |
| CSRF tokens on every state-changing request, including login | A01 | `CsrfViewMiddleware`, `frontend/src/api.ts` |
| Input validation: lengths, types, control characters, 64 KB body limit, election rules | A03 / A04 | `accounts/validators.py`, `elections/serializers.py` |
| Secrets in `.env` (git-ignored), app refuses to start without them | A05 | `config/settings.py`, `.env.example`, `scripts/generate_env.py` |
| Generic error responses, no stack traces to clients | A05 / A09 | `apps/audit/exceptions.py` |
| Invite token in URL fragment and `Referrer-Policy: no-referrer`, so it never reaches server logs or other sites | A01 | `elections/services.py` (`invite_link`), `frontend/src/pages/student/Vote.tsx` |

### Run the security evidence

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -v                       # 70 tests: brute force, SQLi, XSS, access control, crypto, CSRF, validation, voting
bandit -r apps config -x tests  # static analysis
pip-audit -r requirements.txt   # dependency CVEs
cd ..\frontend; npm audit
```

Saved outputs are in `docs/evidence/`, and screenshots of every flow are in `docs/screenshots/`.

---

## 5. Project layout

```
backend/
  config/            settings (env-driven), urls, api_urls
  apps/accounts/     users, roles, clubs, login + lockout, admin API
  apps/elections/    elections, invites, encrypted ballots, tally, receipts
  apps/audit/        audit log, security headers middleware, safe error handler
  tests/             security test suite (pytest)
  scripts/generate_env.py
frontend/
  src/api.ts         fetch wrapper (CSRF header, same-origin cookies)
  src/pages/         auth, student, club, admin pages
  src/components/    logo, layout, charts, results
docs/                screenshots, evidence, presentation, report
```

## 6. Configuration

See `backend/.env.example`. Never commit `backend/.env`. In production set `DJANGO_DEBUG=false`, `SECURE_COOKIES=true`, a PostgreSQL `DATABASE_URL`, real SMTP settings and HTTPS. Django then enables HSTS and redirects HTTP to HTTPS.
