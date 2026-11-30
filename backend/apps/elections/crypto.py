"""Cryptographic helpers for VoteSafe.

* Ballots are encrypted with Fernet (AES-128-CBC + HMAC-SHA256) using a key that
  lives in the environment, not in the database. A stolen DB dump alone does not
  reveal ballot contents.
* Invite tokens, invite codes and voting receipts are stored only as keyed
  HMAC-SHA256 digests, so the DB never holds a usable credential.
"""
import hashlib
import hmac
import json
import secrets

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

# Unambiguous alphabet for human-typed codes (no 0/O, 1/I/L).
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _fernet() -> Fernet:
    return Fernet(settings.BALLOT_ENCRYPTION_KEY.encode())


def encrypt_json(data) -> str:
    return _fernet().encrypt(json.dumps(data, separators=(",", ":")).encode()).decode()


def decrypt_json(token: str):
    try:
        return json.loads(_fernet().decrypt(token.encode()))
    except (InvalidToken, ValueError) as exc:  # tampered or wrong key
        raise ValueError("Ciphertext could not be decrypted") from exc


def keyed_hash(value: str) -> str:
    return hmac.new(
        settings.INVITE_HMAC_KEY.encode(), value.strip().encode(), hashlib.sha256
    ).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


def new_invite_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits of entropy


def new_invite_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def normalize_code(code: str) -> str:
    return "".join(ch for ch in str(code).upper() if ch.isalnum())


def new_receipt() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(16))
    return "VS-" + "-".join(raw[i:i + 4] for i in range(0, 16, 4))


def normalize_receipt(receipt: str) -> str:
    cleaned = normalize_code(receipt)
    if cleaned.startswith("VS"):
        cleaned = cleaned[2:]
    return "VS-" + "-".join(cleaned[i:i + 4] for i in range(0, len(cleaned), 4))
