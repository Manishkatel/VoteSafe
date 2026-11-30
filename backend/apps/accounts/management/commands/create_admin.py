"""Create (or reset) a VoteSafe admin account with a strong random password.

    python manage.py create_admin --email you@usm.edu --name "Your Name"

The password is printed once and stored only as an Argon2id hash.
Admins cannot sign up through the website.
"""
import secrets
import string

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.accounts.security import unlock


class Command(BaseCommand):
    help = "Create or reset an admin account and print a one-time random password."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--name", default="VoteSafe Admin")

    def handle(self, *args, **opts):
        alphabet = string.ascii_letters + string.digits + "!#%+-=?@"
        password = "".join(secrets.choice(alphabet) for _ in range(16))
        email = opts["email"].strip().lower()
        user = User.objects.filter(email=email).first()
        if user is None:
            user = User.objects.create_user(email, password, full_name=opts["name"],
                                            role=User.Role.ADMIN, is_staff=True, is_superuser=True)
            action = "Created"
        else:
            user.role, user.is_active, user.is_staff, user.is_superuser = User.Role.ADMIN, True, True, True
            user.set_password(password)
            user.save()
            action = "Reset"
        unlock(email)
        self.stdout.write(self.style.SUCCESS(f"{action} admin {email}"))
        self.stdout.write(f"Password (shown once, change it after signing in): {password}")
