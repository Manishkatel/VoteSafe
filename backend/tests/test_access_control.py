"""Demo 4 - Broken Access Control (OWASP A01)."""
import pytest

from apps.elections.models import Election

pytestmark = pytest.mark.django_db


def test_anonymous_user_is_rejected(client):
    for url in ["/api/auth/me/", "/api/me/elections/", "/api/club/elections/",
                "/api/admin/users/", "/api/notifications/"]:
        assert client.get(url).status_code == 403


def test_student_cannot_use_admin_api(auth, student):
    c = auth(student)
    for url in ["/api/admin/users/", "/api/admin/audit/", "/api/admin/stats/",
                "/api/admin/elections/"]:
        assert c.get(url).status_code == 403
    res = c.post("/api/admin/users/", {"email": "evil@usm.edu", "full_name": "Evil",
                                       "role": "admin", "password": "Whatever-123456"},
                 format="json")
    assert res.status_code == 403


def test_student_cannot_manage_elections(auth, student, open_election):
    c = auth(student)
    assert c.get("/api/club/elections/").status_code == 403
    assert c.post(f"/api/club/elections/{open_election.id}/close/").status_code == 403


def test_club_cannot_touch_another_clubs_election(auth, other_club, open_election):
    c = auth(other_club.account)
    pk = open_election.id
    assert c.get(f"/api/club/elections/{pk}/").status_code == 404  # IDOR blocked
    assert c.post(f"/api/club/elections/{pk}/close/").status_code == 404
    assert c.get(f"/api/club/elections/{pk}/invites/").status_code == 404
    assert c.get(f"/api/elections/{pk}/results/").status_code == 404
    open_election.refresh_from_db()
    assert open_election.status == Election.Status.PUBLISHED


def test_uninvited_student_cannot_see_results(auth, make_user, open_election):
    outsider = make_user("outsider@usm.edu")
    assert auth(outsider).get(f"/api/elections/{open_election.id}/results/").status_code == 404


def test_club_cannot_invite_non_members(auth, club, make_user):
    outsider = make_user("stranger@usm.edu")
    res = auth(club.account).post("/api/club/elections/", {
        "title": "Sneaky", "method": "plurality",
        "starts_at": "2030-01-01T10:00:00Z", "ends_at": "2030-01-02T10:00:00Z",
        "options": [{"label": "A"}, {"label": "B"}], "voter_ids": [outsider.id],
    }, format="json")
    assert res.status_code == 400
    assert "voter_ids" in res.json()


def test_student_cannot_use_someone_elses_vote_link(auth, open_election, student,
                                                     other_student):
    token, code = open_election.creds[student.id]
    res = auth(other_student).post("/api/vote/verify/", {"token": token, "code": code},
                                   format="json")
    assert res.status_code == 404  # link is bound to the invited account


def test_notifications_are_private(auth, open_election, student, other_student):
    mine = auth(student).get("/api/notifications/").json()["items"]
    theirs = auth(other_student).get("/api/notifications/").json()["items"]
    assert {n["id"] for n in mine}.isdisjoint({n["id"] for n in theirs})
    assert all(n["code"] != mine[0]["code"] for n in theirs)


def test_club_cannot_remove_another_clubs_member(auth, club, other_club):
    membership = club.memberships.first()
    res = auth(other_club.account).delete(f"/api/club/members/{membership.id}/")
    assert res.status_code == 404


def test_admin_cannot_read_ballot_choices(auth, admin_user, open_election):
    res = auth(admin_user).get(f"/api/elections/{open_election.id}/results/")
    assert res.status_code == 200
    assert res.json()["results"] is None  # visibility rule applies to admins too


def test_signup_cannot_create_admin(client):
    res = client.post("/api/auth/register/", {"role": "admin", "full_name": "Sneaky Person",
                      "email": "sneaky@usm.edu", "password": "Sufficiently-Long-9"}, format="json")
    assert res.status_code == 400 and "role" in res.json()
    from apps.accounts.models import User
    assert not User.objects.filter(email="sneaky@usm.edu").exists()


def test_club_signup_needs_admin_approval(client, admin_user):
    from apps.accounts.models import Club, User
    res = client.post("/api/auth/register/", {"role": "club", "full_name": "Club Lead",
                      "email": "newclub@usm.edu", "password": "Sufficiently-Long-9",
                      "club_name": "Chess Society"}, format="json")
    assert res.status_code == 201
    user = User.objects.get(email="newclub@usm.edu")
    assert user.role == "club" and not user.is_active
    assert Club.objects.filter(account=user, name="Chess Society").exists()
    login = client.post("/api/auth/login/", {"email": "newclub@usm.edu",
                        "password": "Sufficiently-Long-9", "role": "club"}, format="json")
    assert login.status_code == 401  # cannot sign in before approval
    client.force_authenticate(admin_user)
    assert client.patch(f"/api/admin/users/{user.id}/", {"is_active": True},
                        format="json").status_code == 200
    client.force_authenticate(None)
    login = client.post("/api/auth/login/", {"email": "newclub@usm.edu",
                        "password": "Sufficiently-Long-9", "role": "club"}, format="json")
    assert login.status_code == 200
