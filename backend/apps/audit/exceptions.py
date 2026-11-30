import logging

from django.core.exceptions import RequestDataTooBig
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("votesafe.security")


def safe_exception_handler(exc, context):
    """DRF errors pass through; anything unexpected becomes a generic 500
    so stack traces / SQL never reach the client (A05 / A09)."""
    if isinstance(exc, RequestDataTooBig):
        return Response({"detail": "Request body is too large."}, status=413)
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response({"detail": "Something went wrong."}, status=500)
    return response
