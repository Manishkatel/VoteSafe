"""Demos 6 & 8 - Session/authentication security (A07) and CSRF protection (A01)."""
import pytest
from django.conf import settings
from rest_framework.test import APIClient

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db


def csrf_client():
    c = APIClient(enforce_csrf_checks=True)
    c.get("/api/auth/csrf/")
    return c, c.cookies[settings.CSRF_COOKIE_NAME].value


def test_login_without_csrf_token_is_rejected(student):
    c = APIClient(enforce_csrf_checks=True)
    res = c.post("/api/auth/login/", {"email": student.email, "password": PASSWORD,
                                      "role": "student"}, format="json")
    assert res.status_code == 403
    assert "CSRF" in res.json()["detail"]


def test_login_with_csrf_token_works_and_sets_hardened_cookie(student):
    c, token = csrf_client()
    res = c.post("/api/auth/login/", {"email": student.email, "password": PASSWORD,
                                      "role": "student"}, format="json",
                 HTTP_X_CSRFTOKEN=token)
    assert res.status_code == 200
    cookie = res.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"


def test_state_change_without_csrf_is_rejected_for_logged_in_user(student, open_election):
    c, token = csrf_client()
    c.post("/api/auth/login/", {"email": student.email, "password": PASSWORD,
                                "role": "student"}, format="json", HTTP_X_CSRFTOKEN=token)
    vote_token, code = open_election.creds[student.id]
    # Forged cross-site request: has the session cookie but no CSRF header.
    res = c.post("/api/vote/cast/", {"token": vote_token, "code": code,
                                     "selection": [open_election.options.first().id]},
                 format="json")
    assert res.status_code == 403


def test_session_id_rotates_on_login(student):
    c, token = csrf_client()
    c.cookies[settings.SESSION_COOKIE_NAME] = "attacker-chosen-session-id"
    c.post("/api/auth/login/", {"email": student.email, "password": PASSWORD,
                                "role": "student"}, format="json", HTTP_X_CSRFTOKEN=token)
    assert c.cookies[settings.SESSION_COOKIE_NAME].value != "attacker-chosen-session-id"


def test_logout_invalidates_session(student):
    c, token = csrf_client()
    c.post("/api/auth/login/", {"email": student.email, "password": PASSWORD,
                                "role": "student"}, format="json", HTTP_X_CSRFTOKEN=token)
    token = c.cookies[settings.CSRF_COOKIE_NAME].value  # rotated at login
    assert c.get("/api/auth/me/").status_code == 200
    assert c.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=token).status_code == 204
    assert c.get("/api/auth/me/").status_code == 403


def test_settings_are_hardened():
    assert settings.SESSION_COOKIE_HTTPONLY
    assert settings.SESSION_COOKIE_AGE <= 8 * 3600
    assert settings.PASSWORD_HASHERS[0].endswith("Argon2PasswordHasher")
    assert settings.X_FRAME_OPTIONS == "DENY"
