"""Brute-force protection for the login endpoint (OWASP A07).

Layered defences:
1. DRF ScopedRateThrottle  -> max N login requests / minute / IP ("login" scope).
2. Per-account lockout     -> after LOGIN_MAX_FAILURES failures for an e-mail, that
                              e-mail is locked for LOGIN_LOCKOUT_MINUTES.
3. Per-IP lockout          -> after LOGIN_IP_MAX_FAILURES failures from one IP
                              (password spraying across many accounts).
4. Every failure is written to the AuditLog with timestamp and IP.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import LoginThrottle


def _keys(email: str, ip: str | None) -> list[tuple[str, int]]:
    keys = [(f"email:{email.strip().lower()}", settings.LOGIN_MAX_FAILURES)]
    if ip:
        keys.append((f"ip:{ip}", settings.LOGIN_IP_MAX_FAILURES))
    return keys


def lockout_remaining(email: str, ip: str | None) -> int:
    """Seconds until the e-mail/IP may try again (0 = not locked)."""
    now = timezone.now()
    remaining = 0
    for key, _limit in _keys(email, ip):
        row = LoginThrottle.objects.filter(key=key).first()
        if row and row.is_locked():
            remaining = max(remaining, int((row.locked_until - now).total_seconds()) + 1)
    return remaining


def register_failure(email: str, ip: str | None) -> bool:
    """Record a failed attempt. Returns True if this failure triggered a lockout."""
    now = timezone.now()
    locked_now = False
    with transaction.atomic():
        for key, limit in _keys(email, ip):
            row, _ = LoginThrottle.objects.select_for_update().get_or_create(key=key)
            window = timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            expired_lock = row.locked_until and row.locked_until <= now
            stale = row.last_failure_at and now - row.last_failure_at > window
            if expired_lock or (stale and not row.is_locked()):
                row.failures = 0  # start a fresh counting window
                row.locked_until = None
            row.failures += 1
            row.last_failure_at = now
            if row.failures >= limit:
                row.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                locked_now = True
            row.save()
    return locked_now


def register_success(email: str) -> None:
    LoginThrottle.objects.filter(key=f"email:{email.strip().lower()}").delete()


def unlock(email: str) -> int:
    deleted, _ = LoginThrottle.objects.filter(key=f"email:{email.strip().lower()}").delete()
    return deleted
