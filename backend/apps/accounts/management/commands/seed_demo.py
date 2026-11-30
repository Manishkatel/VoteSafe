"""Seed FICTIONAL demo data for the class demonstration.

    python manage.py seed_demo            # create (idempotent)
    python manage.py seed_demo --reset    # wipe demo data first

All people, e-mails and clubs below are made up. The shared demo password is
for local testing only and is printed by the command; never reuse it.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.test.utils import override_settings
from django.utils import timezone

from apps.accounts.models import Club, LoginThrottle, Membership, User
from apps.audit.models import AuditLog
from apps.elections import services
from apps.elections.models import Election, Option

DEMO_PASSWORD = "EagleVote#2026"

ADMIN = ("admin@usm.edu", "Avery Admin")
CLUBS = [
    ("csclub@usm.edu", "Morgan Club-Lead", "Computer Science Club",
     "Coding nights, hackathons and tech talks."),
    ("robotics@usm.edu", "Dana Robotics-Lead", "Robotics Society",
     "Build, program and compete with robots."),
]
STUDENTS = [
    ("alex.rivera@usm.edu", "Alex Rivera"),
    ("jordan.lee@usm.edu", "Jordan Lee"),
    ("sam.patel@usm.edu", "Sam Patel"),
    ("taylor.nguyen@usm.edu", "Taylor Nguyen"),
    ("casey.brooks@usm.edu", "Casey Brooks"),
    ("riley.chen@usm.edu", "Riley Chen"),
    ("jamie.ward@usm.edu", "Jamie Ward"),
    ("quinn.harper@usm.edu", "Quinn Harper"),
]


class Command(BaseCommand):
    help = "Create fictional demo accounts, clubs and elections."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend")
    @transaction.atomic
    def handle(self, *args, **opts):
        emails = [ADMIN[0]] + [c[0] for c in CLUBS] + [s[0] for s in STUDENTS]
        if opts["reset"]:
            User.objects.filter(email__in=emails).delete()
            LoginThrottle.objects.all().delete()
            AuditLog.objects.all().delete()
        if User.objects.filter(email=ADMIN[0]).exists():
            self.stdout.write("Demo data already present (use --reset to recreate).")
            return self._print_accounts()

        admin = User.objects.create_user(ADMIN[0], DEMO_PASSWORD, full_name=ADMIN[1],
                                         role=User.Role.ADMIN, is_staff=True, is_superuser=True)
        students = [User.objects.create_user(e, DEMO_PASSWORD, full_name=n) for e, n in STUDENTS]
        clubs = []
        for email, lead, name, desc in CLUBS:
            acct = User.objects.create_user(email, DEMO_PASSWORD, full_name=lead,
                                            role=User.Role.CLUB)
            clubs.append(Club.objects.create(account=acct, name=name, description=desc))
        cs, robotics = clubs
        for s in students[:6]:
            Membership.objects.create(club=cs, user=s)
        Membership.objects.create(club=cs, user=students[7], is_voting_member=False)
        for s in [students[0], students[2], students[4], students[6], students[7]]:
            Membership.objects.create(club=robotics, user=s)

        now = timezone.now()

        # 1. Open plurality election with LIVE results and a few votes already cast.
        president = self._election(
            cs, "Club President 2026", Election.Kind.OFFICER, Election.Method.PLURALITY,
            now - timedelta(hours=2), now + timedelta(days=3), Election.Visibility.LIVE,
            Election.Chart.BAR,
            ["Priya Shah", "Marco Alvarez", "Lena Okafor"],
            "Vote for next year's club president.", students[:6],
        )
        self._cast(president, {students[1]: [0], students[2]: [1], students[3]: [0]})

        # 2. Open approval poll, results only after close.
        self._election(
            cs, "Spring Hackathon Theme", Election.Kind.POLL, Election.Method.APPROVAL,
            now - timedelta(hours=1), now + timedelta(days=5), Election.Visibility.AFTER_CLOSE,
            Election.Chart.DONUT,
            ["AI for Good", "Campus Security", "Climate Tech", "Retro Games"],
            "Pick up to two themes.", students[:6], max_choices=2,
        )

        # 3. Closed referendum with manually released results.
        amendment = self._election(
            robotics, "Constitution Amendment: Dues", Election.Kind.REFERENDUM,
            Election.Method.YES_NO, now - timedelta(days=2), now + timedelta(days=1),
            Election.Visibility.MANUAL, Election.Chart.PIE, ["Yes", "No", "Abstain"],
            "Raise yearly dues from $10 to $15 to fund competition travel.",
            [students[0], students[2], students[4], students[6], students[7]],
        )
        self._cast(amendment, {students[0]: [0], students[2]: [0], students[4]: [1],
                               students[6]: [0]})
        amendment.status = Election.Status.CLOSED
        amendment.closed_at = now - timedelta(hours=3)
        amendment.results_released = True
        amendment.save()

        # 4. Ranked-choice draft, ready to publish during the demo.
        draft = Election.objects.create(
            club=robotics, title="Best Robot Award", kind=Election.Kind.AWARD,
            method=Election.Method.RANKED, starts_at=now, ends_at=now + timedelta(days=2),
            results_visibility=Election.Visibility.AFTER_CLOSE, chart_type=Election.Chart.COLUMN,
            description="Rank the robots from favourite to least favourite.",
        )
        for i, label in enumerate(["Rover X", "ArmBot", "Line Follower", "Drone-7"]):
            Option.objects.create(election=draft, label=label, position=i)
        draft.eligible_voters.set([students[0], students[2], students[4], students[6]])

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        AuditLog.objects.create(actor=admin, action="demo_seeded")
        self._print_accounts()

    def _election(self, club, title, kind, method, starts, ends, vis, chart, labels, desc,
                  voters, max_choices=1):
        e = Election.objects.create(
            club=club, title=title, kind=kind, method=method, starts_at=starts, ends_at=ends,
            results_visibility=vis, chart_type=chart, description=desc,
            max_choices=max_choices, status=Election.Status.PUBLISHED,
        )
        for i, label in enumerate(labels):
            Option.objects.create(election=e, label=label, position=i)
        e.eligible_voters.set(voters)
        e._creds = {v: services.issue_invite(e, v)[1:] for v in voters}
        return e

    def _cast(self, election, votes):
        ids = list(election.options.values_list("id", flat=True))
        for voter, picks in votes.items():
            token, code = election._creds[voter]
            services.cast_ballot(voter, token, code, [ids[p] for p in picks])

    def _print_accounts(self):
        self.stdout.write(f"\nAll demo accounts use password: {DEMO_PASSWORD}")
        self.stdout.write(f"  Admin    {ADMIN[0]}")
        for c in CLUBS:
            self.stdout.write(f"  Club     {c[0]}  ({c[2]})")
        for s in STUDENTS:
            self.stdout.write(f"  Student  {s[0]}")
