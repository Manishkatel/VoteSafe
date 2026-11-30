"""Demo 1 - Brute-force protection (OWASP A07: Identification & Authentication Failures)."""
import pytest

from apps.accounts.models import LoginThrottle
from apps.audit.models import AuditLog

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db
URL = "/api/auth/login/"


def attempt(client, email, password, role="student"):
    return client.post(URL, {"email": email, "password": password, "role": role}, format="json")


class TestAccountLockout:
    def test_account_locks_after_five_failures(self, client, student):
        for _ in range(5):
            assert attempt(client, student.email, "wrong-password").status_code == 401
        # Even the CORRECT password is refused while locked.
        res = attempt(client, student.email, PASSWORD)
        assert res.status_code == 429
        assert "Try again" in res.json()["detail"]
        assert int(res["Retry-After"]) > 0
        assert LoginThrottle.objects.get(key=f"email:{student.email}").is_locked()

    def test_failures_are_audit_logged_with_ip(self, client, student):
        attempt(client, student.email, "nope")
        event = AuditLog.objects.get(action="login_failed")
        assert event.ip_address == "127.0.0.1"
        assert event.detail["email"] == student.email
        assert "nope" not in str(event.detail)  # passwords never logged

    def test_unknown_email_gets_identical_response(self, client, student):
        real = attempt(client, student.email, "bad")
        fake = attempt(client, "ghost@usm.edu", "bad")
        assert real.status_code == fake.status_code == 401
        assert real.json() == fake.json()  # no account enumeration

    def test_wrong_role_is_rejected_generically(self, client, student):
        res = attempt(client, student.email, PASSWORD, role="admin")
        assert res.status_code == 401

    def test_success_resets_counter(self, client, student):
        for _ in range(3):
            attempt(client, student.email, "bad")
        assert attempt(client, student.email, PASSWORD).status_code == 200
        assert not LoginThrottle.objects.filter(key=f"email:{student.email}").exists()

    def test_admin_can_unlock(self, client, student, admin_user):
        for _ in range(5):
            attempt(client, student.email, "bad")
        client.force_authenticate(admin_user)
        assert client.post(f"/api/admin/users/{student.id}/unlock/").status_code == 200
        client.force_authenticate(None)
        assert attempt(client, student.email, PASSWORD).status_code == 200


def test_ip_rate_limit_throttles_rapid_requests(client, student):
    codes = [attempt(client, f"user{i}@usm.edu", "bad").status_code for i in range(12)]
    assert 429 in codes  # "login" scope = 10/min per IP
