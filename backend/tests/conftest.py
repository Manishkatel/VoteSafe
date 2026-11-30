from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Club, Membership, User
from apps.elections import services
from apps.elections.models import Election, Option

PASSWORD = "Test-Passw0rd-Long!"


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    cache.clear()  # DRF throttles live in the cache
    yield
    cache.clear()


@pytest.fixture
def make_user(db):
    def _make(email, role=User.Role.STUDENT, name="Test User"):
        return User.objects.create_user(email, PASSWORD, full_name=name, role=role)
    return _make


@pytest.fixture
def student(make_user):
    return make_user("alice@usm.edu", name="Alice Student")


@pytest.fixture
def other_student(make_user):
    return make_user("bob@usm.edu", name="Bob Student")


@pytest.fixture
def admin_user(make_user):
    return make_user("root@usm.edu", role=User.Role.ADMIN, name="Root Admin")


@pytest.fixture
def club(make_user, student, other_student):
    acct = make_user("club@usm.edu", role=User.Role.CLUB, name="Club Lead")
    c = Club.objects.create(account=acct, name="Chess Club")
    Membership.objects.create(club=c, user=student)
    Membership.objects.create(club=c, user=other_student)
    return c


@pytest.fixture
def other_club(make_user):
    acct = make_user("otherclub@usm.edu", role=User.Role.CLUB, name="Other Lead")
    return Club.objects.create(account=acct, name="Drama Club")


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def auth(client):
    def _auth(user):
        client.force_authenticate(user=user)
        return client
    return _auth


@pytest.fixture
def open_election(club, student, other_student):
    now = timezone.now()
    e = Election.objects.create(
        club=club, title="President", method=Election.Method.PLURALITY,
        starts_at=now - timedelta(hours=1), ends_at=now + timedelta(days=1),
        results_visibility=Election.Visibility.AFTER_CLOSE, status=Election.Status.PUBLISHED,
    )
    for i, label in enumerate(["Ann", "Ben", "Cid"]):
        Option.objects.create(election=e, label=label, position=i)
    e.eligible_voters.set([student, other_student])
    e.creds = {u.id: services.issue_invite(e, u)[1:] for u in (student, other_student)}
    return e
