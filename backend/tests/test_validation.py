"""Demo 7 - Input validation (A03 / A04)."""
from datetime import timedelta

import pytest
from django.utils import timezone

pytestmark = pytest.mark.django_db


def payload(**overrides):
    now = timezone.now()
    data = {"title": "Treasurer", "method": "plurality",
            "starts_at": (now + timedelta(hours=1)).isoformat(),
            "ends_at": (now + timedelta(days=1)).isoformat(),
            "options": [{"label": "A"}, {"label": "B"}]}
    data.update(overrides)
    return data


@pytest.mark.parametrize("bad, field", [
    ({"title": "x" * 151}, "title"),
    ({"title": "ab"}, "title"),
    ({"title": "Bad\x00Title"}, "title"),
    ({"description": "y" * 2001}, "description"),
    ({"options": [{"label": "Only one"}]}, "options"),
    ({"options": [{"label": f"O{i}"} for i in range(21)]}, "options"),
    ({"options": [{"label": "Same"}, {"label": "same"}]}, "options"),
    ({"method": "dictatorship"}, "method"),
    ({"chart_type": "<svg>"}, "chart_type"),
    ({"ends_at": "not-a-date"}, "ends_at"),
    ({"title": 12345}, "title"),
])
def test_bad_election_input_rejected(auth, club, bad, field):
    res = auth(club.account).post("/api/club/elections/", payload(**bad), format="json")
    assert res.status_code == 400
    assert field in res.json() or "non_field_errors" in res.json()


def test_end_before_start_rejected(auth, club):
    now = timezone.now()
    res = auth(club.account).post("/api/club/elections/", payload(
        starts_at=(now + timedelta(days=2)).isoformat(),
        ends_at=(now + timedelta(days=1)).isoformat()), format="json")
    assert res.status_code == 400 and "ends_at" in res.json()


def test_oversized_request_body_rejected(auth, club):
    huge = "z" * (100 * 1024)
    res = auth(club.account).post("/api/club/elections/", payload(description=huge),
                                  format="json")
    assert res.status_code in (400, 413)


def test_malformed_json_rejected(auth, club):
    res = auth(club.account).post("/api/club/elections/", "{not json",
                                  content_type="application/json")
    assert res.status_code == 400


def test_registration_validation(client):
    weak = client.post("/api/auth/register/", {"full_name": "New Person",
                       "email": "new@usm.edu", "password": "password123"}, format="json")
    assert weak.status_code == 400
    domain = client.post("/api/auth/register/", {"full_name": "New Person",
                         "email": "new@gmail.com", "password": "Sufficiently-Long-9"},
                         format="json")
    assert domain.status_code == 400 and "email" in domain.json()
    ok = client.post("/api/auth/register/", {"full_name": "New Person",
                     "email": "new@usm.edu", "password": "Sufficiently-Long-9"}, format="json")
    assert ok.status_code == 201


def test_ballot_with_unknown_or_extra_options_rejected(auth, open_election, student):
    token, code = open_election.creds[student.id]
    c = auth(student)
    ids = list(open_election.options.values_list("id", flat=True))
    for selection in ([999999], ids[:2], [ids[0], ids[0]]):
        res = c.post("/api/vote/cast/", {"token": token, "code": code,
                                         "selection": selection}, format="json")
        assert res.status_code == 400
    assert open_election.ballots.count() == 0
