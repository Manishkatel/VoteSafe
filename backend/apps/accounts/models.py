from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)  # Argon2id via PASSWORD_HASHERS
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=User.Role.ADMIN)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """A VoteSafe account. Login is by e-mail; `role` drives access control."""

    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        CLUB = "club", "Club"
        ADMIN = "admin", "Admin"

    username = None
    email = models.EmailField("email address", unique=True)
    full_name = models.CharField(max_length=120)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}> ({self.role})"

    @property
    def is_student(self) -> bool:
        return self.role == self.Role.STUDENT

    @property
    def is_club(self) -> bool:
        return self.role == self.Role.CLUB

    @property
    def is_vs_admin(self) -> bool:
        return self.role == self.Role.ADMIN


class Club(models.Model):
    """A student organisation. Managed by one `club` role account."""

    account = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="club",
        limit_choices_to={"role": User.Role.CLUB},
    )
    name = models.CharField(max_length=120, unique=True)
    description = models.CharField(max_length=500, blank=True)
    members = models.ManyToManyField(
        User, through="Membership", related_name="clubs", blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    is_voting_member = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["club", "user"], name="unique_membership"),
        ]


class LoginThrottle(models.Model):
    """
    Failed-login counter keyed by e-mail ("email:x@y") or client IP ("ip:1.2.3.4").

    Keyed by the *submitted* e-mail (not the user row) so that unknown and
    known accounts behave identically -> no account enumeration.
    """

    key = models.CharField(max_length=200, unique=True)
    failures = models.PositiveIntegerField(default=0)
    last_failure_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)

    def is_locked(self) -> bool:
        return bool(self.locked_until and self.locked_until > timezone.now())

    def __str__(self) -> str:
        return f"{self.key}: {self.failures} failures"
