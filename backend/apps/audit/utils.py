import logging

from .models import AuditLog

security_logger = logging.getLogger("votesafe.security")


def client_ip(request) -> str | None:
    """Client IP. REMOTE_ADDR only: X-Forwarded-For is attacker-controlled
    unless a trusted proxy strips it, so we do not trust it by default."""
    return request.META.get("REMOTE_ADDR") or None


def log_event(request, action: str, actor=None, **detail) -> AuditLog:
    if actor is None and request is not None and getattr(request, "user", None) is not None:
        actor = request.user if request.user.is_authenticated else None
    ip = client_ip(request) if request is not None else None
    security_logger.info("%s actor=%s ip=%s %s", action, getattr(actor, "pk", None), ip, detail)
    return AuditLog.objects.create(actor=actor, action=action, ip_address=ip, detail=detail)
