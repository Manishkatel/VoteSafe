import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.accounts.models import Club


class Election(models.Model):
    class Kind(models.TextChoices):
        OFFICER = "officer", "Officer election"
        REFERENDUM = "referendum", "Referendum"
        POLL = "poll", "Poll"
        AWARD = "award", "Award"

    class Method(models.TextChoices):
        PLURALITY = "plurality", "Single choice"
        APPROVAL = "approval", "Approval (pick several)"
        RANKED = "ranked", "Ranked choice (instant runoff)"
        YES_NO = "yes_no", "Yes / No"

    class Visibility(models.TextChoices):
        LIVE = "live", "Live, while voting is open"
        AFTER_CLOSE = "after_close", "When voting closes"
        MANUAL = "manual", "When the club releases them"

    class Chart(models.TextChoices):
        BAR = "bar", "Bar"
        COLUMN = "column", "Column"
        PIE = "pie", "Pie"
        DONUT = "donut", "Donut"
        TABLE = "table", "Table"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"

    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="elections")
    title = models.CharField(max_length=150)
    description = models.TextField(max_length=2000, blank=True)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.OFFICER)
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.PLURALITY)
    max_choices = models.PositiveSmallIntegerField(default=1)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    results_visibility = models.CharField(
        max_length=20, choices=Visibility.choices, default=Visibility.AFTER_CLOSE
    )
    results_released = models.BooleanField(default=False)
    chart_type = models.CharField(max_length=10, choices=Chart.choices, default=Chart.BAR)
    # Members the club selected; each receives a single-use invite on publish.
    eligible_voters = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="eligible_elections", blank=True
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-starts_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="election_ends_after_start",
            ),
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def phase(self) -> str:
        """draft | upcoming | open | closed, always computed server-side."""
        now = timezone.now()
        if self.status == self.Status.DRAFT:
            return "draft"
        if self.status == self.Status.CLOSED or now >= self.ends_at:
            return "closed"
        if now < self.starts_at:
            return "upcoming"
        return "open"

    @property
    def is_open(self) -> bool:
        return self.phase == "open"

    def results_visible(self) -> bool:
        """Result-visibility rule, enforced by the backend regardless of the UI."""
        phase = self.phase
        if self.results_visibility == self.Visibility.LIVE:
            return phase in {"open", "closed"}
        if self.results_visibility == self.Visibility.AFTER_CLOSE:
            return phase == "closed"
        return phase == "closed" and self.results_released


class Option(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="options")
    label = models.CharField(max_length=120)
    description = models.CharField(max_length=300, blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["election", "label"], name="unique_option_label"),
        ]

    def __str__(self) -> str:
        return self.label


class Invite(models.Model):
    """Eligibility record: WHO may vote. Holds no information about HOW they voted."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        USED = "used", "Used"
        LOCKED = "locked", "Locked (too many wrong codes)"
        REVOKED = "revoked", "Revoked"

    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="invites")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="invites"
    )
    token_hash = models.CharField(max_length=64, unique=True)
    code_hash = models.CharField(max_length=64)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    code_attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            # One credential per member per election, so a member cannot vote twice.
            models.UniqueConstraint(fields=["election", "user"], name="one_invite_per_voter"),
        ]

    def __str__(self) -> str:
        return f"invite {self.user_id}@{self.election_id} [{self.status}]"


class Ballot(models.Model):
    """Anonymous, encrypted ballot. Deliberately has NO link to a user or invite,
    a random UUID key (no insertion order) and no timestamp, so it cannot be
    joined back to the eligibility table."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="ballots")
    ciphertext = models.TextField()
    receipt_hash = models.CharField(max_length=64, unique=True)

    def __str__(self) -> str:
        return f"ballot {self.id}"


class Notification(models.Model):
    class Kind(models.TextChoices):
        INVITE = "invite", "Vote invitation"
        RESULTS = "results", "Results available"
        INFO = "info", "Info"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    election = models.ForeignKey(
        Election, null=True, blank=True, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.INFO)
    title = models.CharField(max_length=200)
    body = models.CharField(max_length=500, blank=True)
    # Encrypted {"token": ..., "code": ...} so the recipient can open the link from
    # their inbox. Wiped (set to "") as soon as the invite is used or revoked.
    secret_ciphertext = models.TextField(blank=True)
    is_read = models.BooleanField(default=False)
    expired = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
