"""Demos 2 & 3 - SQL injection (A03) and Cross-Site Scripting (A03)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.elections.models import Election

pytestmark = pytest.mark.django_db

SQLI = ["' OR '1'='1", "admin@usm.edu'--", "x'; DROP TABLE accounts_user;--",
        "\" OR 1=1 --", "' UNION SELECT password FROM accounts_user --"]


@pytest.mark.parametrize("payload", SQLI)
def test_sql_injection_in_login_is_rejected(client, student, payload):
    res = client.post("/api/auth/login/",
                      {"email": payload, "password": payload, "role": "student"}, format="json")
    assert res.status_code in (400, 401)
    assert User.objects.filter(email=student.email).exists()  # table intact


@pytest.mark.parametrize("payload", SQLI)
def test_sql_injection_in_admin_search_is_treated_as_text(auth, admin_user, student, payload):
    res = auth(admin_user).get("/api/admin/users/", {"q": payload})
    assert res.status_code == 200
    assert res.json() == []  # matched literally, nothing leaked
    assert User.objects.count() == 2


def test_orm_generates_parameterised_sql():
    qs = User.objects.filter(email__icontains="' OR 1=1 --")
    sql, params = qs.query.sql_with_params()
    assert "' OR 1=1 --" not in sql  # payload is a bound parameter, not SQL text
    assert any("' OR 1=1 --" in str(p) for p in params)


XSS = '<script>alert("xss")</script><img src=x onerror=alert(1)>'


def test_xss_payload_is_stored_as_inert_text(auth, club):
    now = timezone.now()
    res = auth(club.account).post("/api/club/elections/", {
        "title": XSS[:150], "description": XSS, "method": "plurality",
        "starts_at": (now + timedelta(hours=1)).isoformat(),
        "ends_at": (now + timedelta(days=1)).isoformat(),
        "options": [{"label": "<b>A</b>"}, {"label": "B"}],
    }, format="json")
    assert res.status_code == 201
    body = res.json()
    assert body["description"] == XSS  # returned as JSON data, never as HTML
    assert res["Content-Type"] == "application/json"
    assert Election.objects.get().description == XSS


def test_csp_header_blocks_inline_scripts(client):
    res = client.get("/api/auth/csrf/")
    csp = res["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "unsafe-inline" not in csp
    assert "frame-ancestors 'none'" in csp
    assert res["X-Content-Type-Options"] == "nosniff"
    assert res["X-Frame-Options"] == "DENY"
    assert res["Referrer-Policy"] == "no-referrer"
