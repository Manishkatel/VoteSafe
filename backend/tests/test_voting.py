"""Voting integrity: single-use credentials, double-vote prevention, voting window,
result visibility and verifiable receipts (the project's standout feature)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.elections import services
from apps.elections.models import Election, Invite, Notification, Option

pytestmark = pytest.mark.django_db


def cast(c, election, user, option_index=0, code=None):
    token, real_code = election.creds[user.id]
    opt = list(election.options.values_list("id", flat=True))[option_index]
    return c.post("/api/vote/cast/", {"token": token, "code": code or real_code,
                                      "selection": [opt]}, format="json")


def test_full_vote_flow_returns_receipt(auth, open_election, student):
    c = auth(student)
    token, code = open_election.creds[student.id]
    assert c.post("/api/vote/lookup/", {"token": token}, format="json").status_code == 200
    ballot = c.post("/api/vote/verify/", {"token": token, "code": code}, format="json")
    assert ballot.status_code == 200 and len(ballot.json()["options"]) == 3
    res = cast(c, open_election, student)
    assert res.status_code == 201
    assert res.json()["receipt"].startswith("VS-")


def test_link_and_code_expire_after_voting(auth, open_election, student):
    c = auth(student)
    assert cast(c, open_election, student).status_code == 201
    again = cast(c, open_election, student, option_index=1)
    assert again.status_code == 409  # cannot vote twice
    assert open_election.ballots.count() == 1
    note = Notification.objects.get(user=student, kind="invite")
    assert note.expired and note.secret_ciphertext == ""  # link removed from inbox
    inbox = c.get("/api/notifications/").json()["items"]
    assert inbox[0]["link"] is None and inbox[0]["code"] is None


def test_wrong_code_locks_invite_after_five_attempts(auth, open_election, student):
    c = auth(student)
    for _ in range(5):
        assert cast(c, open_election, student, code="AAAA-AAAA").status_code == 400
    assert Invite.objects.get(user=student).status == Invite.Status.LOCKED
    assert cast(c, open_election, student).status_code == 403  # even the right code


def test_reissue_kills_old_link(auth, open_election, student, club):
    old_token, old_code = open_election.creds[student.id]
    invite = Invite.objects.get(user=student, election=open_election)
    res = auth(club.account).post(
        f"/api/club/elections/{open_election.id}/invites/{invite.id}/reissue/")
    assert res.status_code == 200
    c = auth(student)
    res = c.post("/api/vote/verify/", {"token": old_token, "code": old_code}, format="json")
    assert res.status_code == 404


def test_votes_outside_window_rejected(auth, open_election, student):
    open_election.starts_at = timezone.now() + timedelta(hours=1)
    open_election.ends_at = timezone.now() + timedelta(hours=2)
    open_election.save()
    assert cast(auth(student), open_election, student).status_code == 403
    open_election.starts_at = timezone.now() - timedelta(days=2)
    open_election.ends_at = timezone.now() - timedelta(minutes=1)
    open_election.save()
    assert cast(auth(student), open_election, student).status_code == 403


def test_results_hidden_until_close_then_visible(auth, open_election, student, club):
    cast(auth(student), open_election, student)
    url = f"/api/elections/{open_election.id}/results/"
    assert auth(student).get(url).json()["results"] is None
    auth(club.account).post(f"/api/club/elections/{open_election.id}/close/")
    data = auth(student).get(url).json()["results"]
    assert data["total_ballots"] == 1 and data["options"][0]["votes"] == 1


def test_manual_release(auth, open_election, student, club):
    open_election.results_visibility = Election.Visibility.MANUAL
    open_election.save()
    cast(auth(student), open_election, student)
    c = auth(club.account)
    c.post(f"/api/club/elections/{open_election.id}/close/")
    url = f"/api/elections/{open_election.id}/results/"
    assert auth(student).get(url).json()["results"] is None
    auth(club.account).post(f"/api/club/elections/{open_election.id}/release/")
    assert auth(student).get(url).json()["results"] is not None


def test_receipt_verifies_inclusion_without_revealing_choice(auth, open_election, student):
    receipt = cast(auth(student), open_election, student).json()["receipt"]
    res = auth(student).post("/api/receipts/verify/", {"receipt": receipt.lower()},
                             format="json").json()
    assert res["valid"] is True and res["counted"] is True
    assert "selection" not in res and "option" not in str(res).lower()
    bogus = auth(student).post("/api/receipts/verify/", {"receipt": "VS-AAAA-BBBB-CCCC-DDDD"},
                               format="json").json()
    assert bogus["valid"] is False


def test_ranked_choice_instant_runoff(club, student):
    now = timezone.now()
    e = Election.objects.create(club=club, title="IRV", method=Election.Method.RANKED,
                                starts_at=now - timedelta(hours=1),
                                ends_at=now + timedelta(hours=1),
                                status=Election.Status.PUBLISHED)
    a, b, c = (Option.objects.create(election=e, label=x, position=i)
               for i, x in enumerate("ABC"))
    from apps.elections import crypto
    from apps.elections.models import Ballot
    rankings = [[a.id, b.id]] * 4 + [[b.id, a.id]] * 3 + [[c.id, b.id]] * 2
    for r in rankings:
        Ballot.objects.create(election=e, ciphertext=crypto.encrypt_json({"sel": r}),
                              receipt_hash=crypto.keyed_hash(crypto.new_receipt()))
    result = services.tally(e)
    # Round 1: A4 B3 C2 -> C eliminated, its votes go to B -> B wins 5-4.
    assert result["winner_ids"] == [b.id]
    assert result["rounds"][0]["eliminated"] == [c.id]


def test_publish_sends_invites_to_selected_members_only(auth, club, student, other_student):
    now = timezone.now()
    c = auth(club.account)
    res = c.post("/api/club/elections/", {
        "title": "Secretary", "method": "plurality",
        "starts_at": now.isoformat(), "ends_at": (now + timedelta(days=1)).isoformat(),
        "options": [{"label": "X"}, {"label": "Y"}], "voter_ids": [student.id],
    }, format="json")
    pk = res.json()["id"]
    assert c.post(f"/api/club/elections/{pk}/publish/").status_code == 200
    assert Invite.objects.filter(election_id=pk).count() == 1
    assert Notification.objects.filter(user=student, election_id=pk).exists()
    assert not Notification.objects.filter(user=other_student, election_id=pk).exists()
