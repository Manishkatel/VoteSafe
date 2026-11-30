from django.conf import settings


class SecurityHeadersMiddleware:
    """Adds a strict Content-Security-Policy and related headers to every response.

    CSP (script-src 'self', no inline scripts) is the second layer of XSS defence
    after React's automatic output escaping.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", settings.CONTENT_SECURITY_POLICY)
        response.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()"
        )
        response.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        if request.path.startswith("/django-admin/"):
            # Django admin uses classic HTML form posts; with "no-referrer" browsers send
            # "Origin: null" and Django's CSRF origin check would reject every login.
            response["Referrer-Policy"] = "same-origin"
        if request.path.startswith("/api/"):
            # API responses may contain personal data / invite secrets: never cache.
            response["Cache-Control"] = "no-store"
        return response
