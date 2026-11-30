"""Clear all login throttles/lockouts (useful before a live demo)."""
from django.core.management.base import BaseCommand

from apps.accounts.models import LoginThrottle


class Command(BaseCommand):
    help = "Remove every login failure counter and lockout."

    def handle(self, *args, **opts):
        n, _ = LoginThrottle.objects.all().delete()
        self.stdout.write(self.style.SUCCESS(f"Cleared {n} throttle record(s)."))
