"""Demos 5, 9, 10 - Database security, encryption, secrets management (OWASP A02)."""
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.db import connection

from apps.elections import crypto, services
from apps.elections.models import Ballot, Invite, Notification

pytestmark = pytest.mark.django_db
BACKEND = Path(settings.BASE_DIR)


def test_passwords_are_hashed_with_argon2(student):
    with connection.cursor() as cur:
        cur.execute("SELECT password FROM accounts_user WHERE id = %s", [student.id])
        stored = cur.fetchone()[0]
    assert stored.startswith("argon2$argon2id$")
    assert "Test-Passw0rd" not in stored


def test_ballot_is_encrypted_and_unlinked(open_election, student):
    token, code = open_election.creds[student.id]
    option = open_election.options.first()
    services.cast_ballot(student, token, code, [option.id])
    ballot = Ballot.objects.get()
    with connection.cursor() as cur:
        cur.execute("SELECT * FROM elections_ballot")
        raw_row = cur.fetchone()
        cols = [c[0] for c in cur.description]
    assert set(cols) == {"id", "election_id", "ciphertext", "receipt_hash"}  # no user, no time
    assert "sel" not in ballot.ciphertext  # plaintext JSON is not visible
    assert ballot.ciphertext.startswith("gAAAAA")  # Fernet token
    assert crypto.decrypt_json(ballot.ciphertext)["sel"] == [option.id]
    assert student.email not in str(raw_row)


def test_tampered_ballot_is_detected(open_election, student):
    token, code = open_election.creds[student.id]
    services.cast_ballot(student, token, code, [open_election.options.first().id])
    ballot = Ballot.objects.get()
    ballot.ciphertext = ballot.ciphertext[:-6] + "AAAAAA"
    with pytest.raises(ValueError):
        crypto.decrypt_json(ballot.ciphertext)


def test_invite_secrets_are_stored_hashed(open_election, student):
    token, code = open_election.creds[student.id]
    invite = Invite.objects.get(election=open_election, user=student)
    assert invite.token_hash != token and len(invite.token_hash) == 64
    assert code not in invite.code_hash
    note = Notification.objects.get(user=student, kind="invite")
    assert token not in note.secret_ciphertext and code not in note.secret_ciphertext


def test_secrets_come_from_environment_not_source():
    pattern = re.compile(
        r"(SECRET_KEY|BALLOT_ENCRYPTION_KEY|INVITE_HMAC_KEY)\s*=\s*['\"][^'\"]{12,}['\"]")
    for path in (BACKEND / "config").glob("*.py"):
        assert not pattern.search(path.read_text()), f"hard-coded secret in {path}"
    assert (BACKEND / ".env.example").exists()
    gitignore = (BACKEND.parent / ".gitignore").read_text()
    assert ".env" in gitignore


def test_missing_secret_fails_closed(monkeypatch):
    from django.core.exceptions import ImproperlyConfigured

    from config.settings import env
    monkeypatch.delenv("SOME_MISSING_SECRET", raising=False)
    with pytest.raises(ImproperlyConfigured):
        env("SOME_MISSING_SECRET", required=True)
