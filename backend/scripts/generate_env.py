"""Create backend/.env from .env.example with fresh random secrets.

Usage:  python scripts/generate_env.py [--force]
The generated .env is git-ignored and must never be committed.
"""
import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

BASE = Path(__file__).resolve().parents[1]


def main() -> None:
    target = BASE / ".env"
    if target.exists() and "--force" not in sys.argv:
        print(".env already exists (use --force to replace).")
        return
    values = {
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
        "BALLOT_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "INVITE_HMAC_KEY": secrets.token_urlsafe(48),
    }
    lines = []
    for line in (BASE / ".env.example").read_text().splitlines():
        key = line.split("=", 1)[0]
        lines.append(f"{key}={values[key]}" if key in values else line)
    target.write_text("\n".join(lines) + "\n")
    print(f"Wrote {target} with new random secrets.")


if __name__ == "__main__":
    main()
