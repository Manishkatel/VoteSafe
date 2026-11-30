"""Builds docs/VoteSafe_Team8_Final_Report.pdf.

Edit the text below and re-run:  python docs/report/build_report.py
Needs: pip install reportlab pillow
"""
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

DOCS = Path(__file__).resolve().parents[1]
SHOTS = DOCS / "screenshots"
OUT = DOCS / "VoteSafe_Team8_Final_Report.pdf"

INK = colors.HexColor("#0b0b0b")
GOLD = colors.HexColor("#ffd046")
SOFT = colors.HexColor("#fff6d6")
GRAY = colors.HexColor("#f3f3f0")
MUTED = colors.HexColor("#5f5f5f")

ss = getSampleStyleSheet()
body = ParagraphStyle("body", parent=ss["Normal"], fontName="Helvetica", fontSize=10, leading=14,
                      spaceAfter=6, alignment=TA_LEFT)
small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11)
cell = ParagraphStyle("cell", parent=body, fontSize=8.5, leading=11, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")
code = ParagraphStyle("code", parent=cell, fontName="Courier", fontSize=7.8, leading=10)
h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=15, leading=19, spaceBefore=10,
                    spaceAfter=6, textColor=INK)
h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=6,
                    spaceAfter=4)
caption = ParagraphStyle("cap", parent=small, textColor=MUTED, spaceAfter=10)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=3)


def P(text, style=body):
    return Paragraph(text, style)


def bullets(items):
    return [Paragraph(t, bullet, bulletText="•") for t in items]


def shot(name, width, cap, crop=None, path=None):
    p = path or SHOTS / f"{name}.png"
    im = PILImage.open(p)
    if crop:
        w, h = im.size
        im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
        tmp = DOCS / "report" / f"_crop_{name}.png"
        im.save(tmp)
        p = tmp
    w, h = im.size
    return KeepTogether([Image(str(p), width=width, height=width * h / w), P(cap, caption)])


def table(rows, widths, header=True, styles=None):
    def mk(i, c):
        if not isinstance(c, str):
            return c
        if header and i == 0:
            return P(c, cellb)
        if c.startswith("`"):
            return P(c.replace("`", ""), code)
        return P(c, cell)
    data = [[mk(i, c) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d8d8d4")),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), GOLD))
    for i in range(1 if header else 0, len(rows)):
        if i % 2 == 0:
            st.append(("BACKGROUND", (0, i), (-1, i), GRAY))
    t.setStyle(TableStyle(st + (styles or [])))
    return t


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(0.75 * inch, 0.5 * inch, "VoteSafe · Team 8 · Final Report")
    canvas.drawRightString(7.75 * inch, 0.5 * inch, f"{doc.page}")
    canvas.restoreState()


story = []
logo = DOCS / "votesafe_logo.png"
title = Table([[Image(str(logo), width=1.25 * inch, height=1.25 * inch * 600 / 810),
                [P("<font size=24><b>VoteSafe</b></font>", body), Spacer(1, 8),
                 P("Final Report: a secure, anonymous voting platform for student clubs", body),
                 P("Team 8: Marcus Watson, Manish Katel, Muhammad Haad Imran, Tobechukwu Ikenwe", small),
                 P("Software Security · The University of Southern Mississippi · November 2026", small)]]],
              colWidths=[1.5 * inch, 5.5 * inch])
title.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                           ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
story += [title, Spacer(1, 10)]

# 1 ---------------------------------------------------------------------------
story += [P("1. The problem and what we built", h1)]
story += [P("College clubs run elections for officers, budgets and awards, usually with paper slips or generic form "
            "tools. Those approaches fail in four ways that destroy trust: non-members or forwarded links can vote, "
            "the same person can vote twice, a voter's choice can be traced back to them, and results can be seen "
            "early or by the wrong people.")]
story += [P("VoteSafe is a web application with three roles. <b>Clubs</b> create elections and choose the type "
            "(officer election, referendum, poll, award), the voting system (single choice, approval, ranked choice "
            "with instant runoff, or yes/no), the eligible members, when results become visible (live, after close, "
            "or on manual release) and how they are visualised (bar, column, pie, donut or table). Publishing sends "
            "every selected member a private link and an 8-character code, much like a meeting link and passcode. "
            "<b>Students</b> sign in, open the link, enter the code and vote; the link and code expire immediately "
            "and the student receives a receipt that proves the ballot was counted without revealing the choice. "
            "<b>Admins</b> manage accounts, unlock locked-out users and read the security audit log, but see the "
            "same sealed results as everyone else.")]
story += [P("Changes from the proposal: CAPTCHA was replaced by layered rate limiting and lockout (an external "
            "CAPTCHA script would break our strict Content Security Policy); we added account-bound invitations, "
            "four voting systems, per-election chart types and a public list of counted-ballot fingerprints. "
            "PostgreSQL remains the production database via <font face=Courier>DATABASE_URL</font>, with SQLite as "
            "a zero-setup fallback for the demo.")]

# 2 ---------------------------------------------------------------------------
story += [P("2. Technology stack and justification", h1)]
story += [table([
    ["Layer", "Choice", "Why it helps security"],
    ["Frontend", "React 19 + TypeScript (Vite), plain CSS, SVG charts",
     "React escapes all interpolated text by default; TypeScript catches malformed ballot data at build time; no "
     "chart library or CDN means nothing outside our origin, so CSP can be <i>script-src 'self'</i>."],
    ["API", "Django 5.2 + Django REST Framework",
     "Built-in CSRF middleware, session handling, Argon2 support and an ORM; DRF adds permission classes, "
     "serializers for validation and throttling."],
    ["Crypto", "cryptography (Fernet), HMAC-SHA256, Argon2id",
     "Authenticated encryption for ballots; keyed hashes for tokens, codes and receipts; memory-hard password "
     "hashing."],
    ["Database", "PostgreSQL (SQLite for demo)",
     "ACID transactions and row locks (<i>SELECT … FOR UPDATE</i>) prevent double voting under concurrency; "
     "unique and check constraints enforce rules even if code is wrong."],
    ["Testing", "pytest-django, Bandit, pip-audit, npm audit",
     "70 automated security tests; static analysis; dependency CVE scans."],
], [0.9 * inch, 2.0 * inch, 4.1 * inch])]
story += [Spacer(1, 6), P("Requests flow React → (same-origin) Django middleware (security headers, session, CSRF) → "
                          "DRF permission and throttle checks → serializers → services layer "
                          "(<font face=Courier>elections/services.py</font>, <font face=Courier>crypto.py</font>) → "
                          "ORM → database. Secrets live only in a git-ignored <font face=Courier>.env</font>; "
                          "the application refuses to start without them.")]

# 3 ---------------------------------------------------------------------------
story += [P("3. OWASP Top 10 mapping", h1)]
story += [table([
    ["OWASP 2021", "Vulnerability", "Defense in VoteSafe", "Code location"],
    ["A01 Broken Access Control", "Student calls admin API; club edits another club's election by id (IDOR); "
     "forwarded vote link", "Role permission class on every view; club querysets filtered by owner (foreign ids "
     "return 404); invite bound to the invited user", "`accounts/permissions.py`, `elections/views.py` "
     "(_own_election), `services.py` (_locked_invite_for)"],
    ["A01 / CSRF", "Forged cross-site vote or login", "CSRF token required on every unsafe request including "
     "login; SameSite=Lax cookies", "`config/settings.py`, `accounts/views.py`, `frontend/src/api.ts`"],
    ["A02 Cryptographic Failures", "DB leak reveals passwords, ballots, reusable links",
     "Argon2id hashes; Fernet-encrypted ballots with key in env; tokens, codes, receipts stored as HMAC-SHA256",
     "`config/settings.py` (PASSWORD_HASHERS), `elections/crypto.py`"],
    ["A03 Injection (SQL)", "' OR 1=1 -- in login or search", "Django ORM only, parameterised queries; no raw SQL",
     "`all views; tests/test_injection_xss.py`"],
    ["A03 Injection (XSS)", "&lt;script&gt; in election titles or options", "React output escaping; strict CSP "
     "without inline scripts; JSON-only API responses", "`audit/middleware.py`, `config/settings.py`"],
    ["A04 Insecure Design", "Double voting, ballot-to-voter linkage, results leaked early",
     "One invite per (election, user); row-locked atomic cast; ballot table has no user, no timestamp, random UUID; "
     "visibility rule enforced server-side", "`elections/models.py`, `elections/services.py`"],
    ["A05 Security Misconfiguration", "Debug pages, stack traces, hard-coded secrets, clickjacking",
     "Secrets from env; generic error handler; X-Frame-Options DENY, nosniff, no-referrer, HSTS in production",
     "`config/settings.py`, `audit/exceptions.py`"],
    ["A06 Vulnerable Components", "Known CVEs in dependencies", "Pinned versions; pip-audit and npm audit "
     "report 0 vulnerabilities", "`requirements.txt`, `docs/evidence/`"],
    ["A07 Identification & Auth Failures", "Brute force, password spraying, account enumeration, session fixation",
     "10 logins/min/IP; 5-failure / 15-minute account lockout; 20-failure IP lockout; identical errors for unknown "
     "accounts; session id rotated at login; HttpOnly cookies", "`accounts/security.py`, `accounts/views.py`"],
    ["A09 Logging & Monitoring", "Attacks go unnoticed", "Append-only audit log of logins, lockouts, CSRF "
     "rejections and vote events (never passwords, codes or choices)", "`audit/models.py`, `audit/utils.py`"],
], [1.15 * inch, 1.6 * inch, 2.45 * inch, 1.8 * inch])]

# 4 ---------------------------------------------------------------------------
story += [P("4. Threat model, remaining risks and future work", h1)]
story += [P("<b>Assets:</b> ballot choices, voter eligibility, invite links and codes, account credentials, "
            "and the integrity of tallies. <b>Actors:</b> outside attacker, curious or malicious student, rogue "
            "club officer, compromised admin account, and an attacker with a copy of the database.")]
story += [table([
    ["Threat (STRIDE)", "Example", "Mitigation"],
    ["Spoofing", "Guessing a member's password; using someone else's vote link",
     "Argon2id + lockout + rate limit; invite bound to account + one-time code"],
    ["Tampering", "Editing a ballot row; replaying a vote", "Fernet MAC detects modified ciphertext; invite "
     "burned in the same transaction that stores the ballot"],
    ["Repudiation", "Club claims it never closed an election", "Audit log with actor, IP and time"],
    ["Information disclosure", "Learning who voted for whom", "No ballot-to-user link, no timestamp, random ids, "
     "receipts sorted by hash; results sealed until the rule allows"],
    ["Denial of service", "Flooding login or code endpoints", "DRF throttles; 64 KB request body limit"],
    ["Elevation of privilege", "Student becomes admin; club reads another club's data", "Server-side RBAC and "
     "owner-scoped queries, covered by tests"],
], [1.4 * inch, 2.4 * inch, 3.2 * inch])]
story += [Spacer(1, 6), P("<b>Biggest remaining risk.</b> An attacker who controls the running server holds both "
                          "the database and the ballot key, so they could decrypt ballots and attempt timing "
                          "correlation. With <i>live</i> results in a very small election, an observer can also "
                          "infer one person's vote by watching the tally change. We minimised this by keeping the key "
                          "outside the database and repository, removing every join path between ballots and voters, "
                          "defaulting results to <i>after close</i>, and preventing admins from viewing ballots.")]
story += [P("<b>With more time</b> we would add threshold decryption so no single person holds the ballot key, store "
            "keys in a KMS or HSM, use mix-net shuffling or homomorphic tallying, add multi-factor authentication "
            "for club and admin accounts, run OWASP ZAP and Semgrep in CI, and ship hardened deployment "
            "(TLS, least-privilege PostgreSQL role, encrypted backups).")]

# 5 ---------------------------------------------------------------------------
story += [P("5. Evidence: protections working", h1)]
story += [P("All screenshots come from the running application with fictional demo accounts. Raw outputs are in "
            "<font face=Courier>docs/evidence/</font>.", small)]
story += [shot("15_bruteforce_lockout", 3.3 * inch, "Figure 1. Brute force (attack mode): after five wrong "
               "passwords the correct password is refused for 15 minutes.", crop=(0.52, 0.12, 0.98, 0.86))]
story += [shot("16_admin_overview", 6.6 * inch, "Figure 2. Admin view of the same attack: the locked e-mail, "
               "the IP counter and audit-logged failures with timestamps and IP.", crop=(0.08, 0.0, 0.92, 0.75))]
story += [shot("access_control_evidence", 6.6 * inch, "Figure 3. Broken access control test against the live API: "
               "a student gets 403 on admin endpoints; another club gets 404 on the CS Club's election; a request "
               "without a CSRF token gets 403.")]
story += [shot("db_evidence", 6.6 * inch, "Figure 4. Database security: Argon2id password hashes, Fernet "
               "ciphertext ballots with no user or time column, and invites stored only as HMAC digests.")]
story += [shot("11_xss_rendered_as_text", 6.0 * inch, "Figure 5. XSS: an election titled "
               "&lt;img src=x onerror=alert(\"xss\")&gt; and an option &lt;script&gt;alert(1)&lt;/script&gt; are "
               "displayed as plain text.", crop=(0.08, 0.05, 0.92, 0.45))]
story += [shot("headers_evidence", 6.6 * inch, "Figure 6. Security headers returned by Django, including the "
               "strict Content-Security-Policy.")]
story += [shot("05_vote_receipt", 3.6 * inch, "Figure 7. After voting, the student receives a receipt and the "
               "link and code expire.", crop=(0.24, 0.04, 0.76, 0.6))]
story += [table([
    ["Automated evidence", "Result"],
    ["pytest -v (70 tests: brute force, SQLi, XSS/CSP, access control, crypto/DB, CSRF/session, validation, voting)",
     "70 passed in 12.8 s"],
    ["bandit -r apps config", "0 high, 0 medium; 4 low (reviewed: demo seed password, empty-string arguments)"],
    ["pip-audit -r requirements.txt", "No known vulnerabilities found"],
    ["npm audit (frontend)", "found 0 vulnerabilities"],
], [4.6 * inch, 2.4 * inch])]

# 6 ---------------------------------------------------------------------------
story += [P("6. Individual contributions and lessons learned", h1)]
members = [
    ("Marcus Watson: Database architecture and integrity",
     "Designed the schema that separates eligibility records (Invite) from ballots, and the unique and check "
     "constraints plus atomic, row-locked transactions that stop duplicate voting.",
     "Lesson: anonymity is a schema decision; a single timestamp or foreign key on the ballot table would have "
     "undone all the encryption."),
    ("Manish Katel: Backend",
     "Built login handling, Argon2 hashing, role-based access control and election management, and enforced "
     "eligibility and result-visibility rules on the backend.",
     "Lesson: every rule the UI shows must be re-checked on the server, because the API is the real attack "
     "surface."),
    ("Muhammad Haad Imran: Frontend",
     "Built the React and TypeScript interface for browsing elections, creating them and casting ballots, with "
     "client-side validation and clear error messages.",
     "Lesson: keeping the frontend free of inline scripts and third-party CDNs is what made a strict CSP "
     "possible."),
    ("Tobechukwu Ikenwe: Security and verification",
     "Designed voting receipts that prove inclusion without leaking the ballot, and led security testing with "
     "automated tests, Bandit and dependency audits.",
     "Lesson: writing the attack as a test first turned each protection into something we could prove, not just "
     "describe."),
]
for name, did, lesson in members:
    story += [KeepTogether([P(name, h2), P(did + " " + lesson)])]


def build():
    doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.75 * inch, title="VoteSafe Final Report",
                            author="Team 8")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    for tmp in (DOCS / "report").glob("_crop_*.png"):
        tmp.unlink()
    print("wrote", OUT)


if __name__ == "__main__":
    build()
