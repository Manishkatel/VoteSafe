from django.http import JsonResponse

from .utils import log_event


def csrf_failure(request, reason=""):
    """JSON 403 for CSRF failures (logged as a possible cross-site request forgery)."""
    log_event(request, "csrf_rejected", path=request.path[:200], reason=reason[:120])
    return JsonResponse({"detail": "CSRF verification failed. Refresh the page and try again."},
                        status=403)
