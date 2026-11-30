from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Membership, User
from apps.accounts.permissions import IsClub, IsStudent
from apps.audit.utils import log_event

from . import crypto, services
from .models import Election, Invite, Notification
from .serializers import (
    CastSerializer, CodeSerializer, ElectionDetailSerializer, ElectionSummarySerializer,
    ElectionWriteSerializer, ReceiptSerializer, TokenSerializer, VoterAddSerializer,
)


def _voting_error(exc: services.VotingError) -> Response:
    return Response({"detail": exc.message}, status=exc.status)


# ---------------------------------------------------------------------------
# Club: manage own elections. Every queryset is filtered by the caller's club,
# so another club's election id simply returns 404 (no IDOR).
# ---------------------------------------------------------------------------

def _own_election(request, pk) -> Election:
    return get_object_or_404(
        Election.objects.select_related("club").prefetch_related("options"),
        pk=pk, club=request.user.club,
    )


class ClubElectionListView(APIView):
    permission_classes = [IsClub]

    def get(self, request):
        qs = Election.objects.filter(club=request.user.club).select_related("club")
        data = ElectionSummarySerializer(qs, many=True).data
        counts = {
            e.id: (e.invites.exclude(status=Invite.Status.REVOKED).count(),
                   e.invites.filter(status=Invite.Status.USED).count())
            for e in qs
        }
        for row in data:
            row["invited"], row["voted"] = counts[row["id"]]
        return Response(data)

    def post(self, request):
        ser = ElectionWriteSerializer(data=request.data, context={"club": request.user.club})
        ser.is_valid(raise_exception=True)
        election = ser.save()
        log_event(request, "election_created", election=election.id)
        return Response(ElectionDetailSerializer(election).data, status=status.HTTP_201_CREATED)


class ClubElectionDetailView(APIView):
    permission_classes = [IsClub]

    def get(self, request, pk):
        return Response(ElectionDetailSerializer(_own_election(request, pk)).data)

    def patch(self, request, pk):
        election = _own_election(request, pk)
        if election.status != Election.Status.DRAFT:
            return Response({"detail": "Only draft elections can be edited."}, status=409)
        ser = ElectionWriteSerializer(election, data=request.data, partial=True,
                                      context={"club": request.user.club})
        ser.is_valid(raise_exception=True)
        ser.save()
        log_event(request, "election_updated", election=election.id)
        return Response(ElectionDetailSerializer(election).data)

    def delete(self, request, pk):
        election = _own_election(request, pk)
        if election.status != Election.Status.DRAFT:
            return Response({"detail": "Only draft elections can be deleted."}, status=409)
        log_event(request, "election_deleted", election=election.id)
        election.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublishView(APIView):
    """Publish a draft and send every selected member a single-use link + code."""

    permission_classes = [IsClub]

    def post(self, request, pk):
        with transaction.atomic():
            election = get_object_or_404(
                Election.objects.select_for_update(), pk=pk, club=request.user.club
            )
            if election.status != Election.Status.DRAFT:
                return Response({"detail": "Election is already published."}, status=409)
            if election.ends_at <= timezone.now():
                return Response({"detail": "End time is in the past. Edit the dates first."},
                                status=400)
            voters = list(election.eligible_voters.filter(is_active=True))
            if not voters:
                return Response({"detail": "Select at least one voter first."}, status=400)
            election.status = Election.Status.PUBLISHED
            election.save(update_fields=["status"])
            for voter in voters:
                services.issue_invite(election, voter)
        log_event(request, "election_published", election=election.id, invites=len(voters))
        return Response(ElectionDetailSerializer(election).data)


class CloseView(APIView):
    permission_classes = [IsClub]

    def post(self, request, pk):
        election = _own_election(request, pk)
        if election.status != Election.Status.PUBLISHED:
            return Response({"detail": "Only published elections can be closed."}, status=409)
        election.status = Election.Status.CLOSED
        election.closed_at = timezone.now()
        election.save(update_fields=["status", "closed_at"])
        # Unused links die with the election.
        for invite in election.invites.filter(status=Invite.Status.PENDING):
            services.expire_invite_notifications(invite)
        log_event(request, "election_closed", election=election.id)
        _notify_results(election)
        return Response(ElectionDetailSerializer(election).data)


class ReleaseResultsView(APIView):
    permission_classes = [IsClub]

    def post(self, request, pk):
        election = _own_election(request, pk)
        if election.phase != "closed":
            return Response({"detail": "Close the election before releasing results."},
                            status=409)
        election.results_released = True
        election.save(update_fields=["results_released"])
        log_event(request, "results_released", election=election.id)
        _notify_results(election)
        return Response(ElectionDetailSerializer(election).data)


def _notify_results(election: Election) -> None:
    if not election.results_visible():
        return
    voter_ids = election.invites.values_list("user_id", flat=True)
    Notification.objects.bulk_create([
        Notification(user_id=uid, election=election, kind=Notification.Kind.RESULTS,
                     title=f"Results: {election.title}",
                     body=f"Results from {election.club.name} are available.")
        for uid in voter_ids
    ])


class InviteListView(APIView):
    """Club view of the eligibility list: who is invited / has voted (never how)."""

    permission_classes = [IsClub]

    def get(self, request, pk):
        election = _own_election(request, pk)
        rows = election.invites.select_related("user").order_by("user__full_name")
        invited = {
            i.user_id: {"invite_id": i.id, "status": i.status, "sent_at": i.sent_at,
                        "used_at": i.used_at}
            for i in rows
        }
        members = Membership.objects.filter(club=request.user.club).select_related("user")
        data = []
        for m in members.order_by("user__full_name"):
            entry = {"user_id": m.user_id, "full_name": m.user.full_name, "email": m.user.email,
                     "is_voting_member": m.is_voting_member,
                     "eligible": election.eligible_voters.filter(id=m.user_id).exists()}
            entry.update(invited.get(m.user_id, {"invite_id": None, "status": None}))
            data.append(entry)
        return Response(data)

    def post(self, request, pk):
        """Add more voters to a published election (they get invites immediately)."""
        election = _own_election(request, pk)
        if election.phase in ("draft", "closed"):
            return Response({"detail": "Voters can be added only while the election is published"
                                       " and not closed."}, status=409)
        ser = VoterAddSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ids = set(ser.validated_data["user_ids"])
        users = list(User.objects.filter(
            id__in=ids, is_active=True, memberships__club=request.user.club,
            memberships__is_voting_member=True,
        ))
        if len(users) != len(ids):
            return Response({"detail": "Only your club's voting members can be invited."},
                            status=400)
        sent = 0
        for user in users:
            if election.invites.filter(user=user).exists():
                continue
            election.eligible_voters.add(user)
            services.issue_invite(election, user)
            sent += 1
        log_event(request, "invites_added", election=election.id, count=sent)
        return Response({"sent": sent})


class InviteActionView(APIView):
    """Re-issue (new link + code, old ones die) or revoke a member's credential."""

    permission_classes = [IsClub]

    def post(self, request, pk, invite_id, action):
        election = _own_election(request, pk)
        invite = get_object_or_404(Invite, pk=invite_id, election=election)
        if election.phase == "closed":
            return Response({"detail": "Election is closed."}, status=409)
        if invite.status == Invite.Status.USED:
            return Response({"detail": "This member has already voted."}, status=409)
        if action == "reissue":
            services.issue_invite(election, invite.user)
        elif action == "revoke":
            invite.status = Invite.Status.REVOKED
            invite.save(update_fields=["status"])
            services.expire_invite_notifications(invite)
        else:
            return Response(status=404)
        log_event(request, f"invite_{action}", election=election.id, invite=invite.id)
        return Response({"detail": "Done."})


# ---------------------------------------------------------------------------
# Results (club owner, admin, or an invited voter), visibility enforced here.
# ---------------------------------------------------------------------------

class ResultsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        election = get_object_or_404(Election.objects.select_related("club"), pk=pk)
        user = request.user
        is_owner = user.role == User.Role.CLUB and getattr(user, "club", None) == election.club
        is_admin = user.role == User.Role.ADMIN
        is_voter = election.invites.filter(user=user).exclude(
            status=Invite.Status.REVOKED).exists()
        if not (is_owner or is_admin or is_voter):
            # 404 rather than 403: do not confirm the election exists.
            return Response({"detail": "Not found."}, status=404)

        base = ElectionSummarySerializer(election).data
        base["turnout"] = {
            "invited": election.invites.exclude(status=Invite.Status.REVOKED).count(),
            "voted": election.invites.filter(status=Invite.Status.USED).count(),
        }
        if not election.results_visible():
            return Response({"election": base, "results": None,
                             "hidden_reason": _hidden_reason(election)})
        return Response({"election": base, "results": services.tally(election)})


def _hidden_reason(election: Election) -> str:
    if election.phase in ("draft", "upcoming"):
        return "Voting has not started yet."
    if election.results_visibility == Election.Visibility.AFTER_CLOSE:
        return "Results appear when voting closes."
    if election.results_visibility == Election.Visibility.MANUAL:
        return ("Results appear when the club releases them." if election.phase == "closed"
                else "Results appear after voting closes and the club releases them.")
    return "Results are not available yet."


# ---------------------------------------------------------------------------
# Student: my elections, inbox, voting
# ---------------------------------------------------------------------------

class MyElectionsView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        invites = (Invite.objects.filter(user=request.user)
                   .exclude(status=Invite.Status.REVOKED)
                   .select_related("election", "election__club")
                   .order_by("-election__ends_at"))
        out = []
        for inv in invites:
            row = ElectionSummarySerializer(inv.election).data
            row["invite_status"] = inv.status
            out.append(row)
        return Response(out)


class MyClubsView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        rows = Membership.objects.filter(user=request.user).select_related("club")
        return Response([{"id": m.club.id, "name": m.club.name,
                          "description": m.club.description,
                          "is_voting_member": m.is_voting_member} for m in rows])


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        out = []
        for n in Notification.objects.filter(user=request.user)[:100]:
            item = {"id": n.id, "kind": n.kind, "title": n.title, "body": n.body,
                    "is_read": n.is_read, "expired": n.expired, "created_at": n.created_at,
                    "election_id": n.election_id, "link": None, "code": None}
            if n.kind == Notification.Kind.INVITE and not n.expired and n.secret_ciphertext:
                secret = crypto.decrypt_json(n.secret_ciphertext)
                item["link"] = services.invite_link(secret["token"])
                item["token"] = secret["token"]
                item["code"] = secret["code"]
            out.append(item)
        unread = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({"unread": unread, "items": out})


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk=None):
        qs = Notification.objects.filter(user=request.user)  # only the caller's own
        if pk is not None:
            qs = qs.filter(pk=pk)
        qs.update(is_read=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class VoteLookupView(APIView):
    """Step 1: the link (#t=token) is opened. Show which election it is for."""

    permission_classes = [IsStudent]
    throttle_scope = "vote"

    def post(self, request):
        ser = TokenSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        invite = Invite.objects.select_related("election", "election__club").filter(
            token_hash=crypto.keyed_hash(ser.validated_data["token"]), user=request.user,
        ).first()
        if invite is None:
            log_event(request, "vote_link_invalid")
            return Response({"detail": "This voting link is invalid or has expired."},
                            status=404)
        data = ElectionSummarySerializer(invite.election).data
        data["invite_status"] = invite.status
        return Response(data)


class VoteVerifyView(APIView):
    """Step 2: link + code are checked; the ballot (options) is returned."""

    permission_classes = [IsStudent]
    throttle_scope = "vote"

    def post(self, request):
        ser = CodeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            election = services.verify_credentials(
                request.user, ser.validated_data["token"], ser.validated_data["code"])
        except services.VotingError as exc:
            log_event(request, "vote_code_failed", reason=exc.message)
            return _voting_error(exc)
        return Response(ElectionDetailSerializer(election).data | {"voter_ids": None,
                                                                   "turnout": None})


class VoteCastView(APIView):
    """Step 3: cast. Returns a one-time receipt that proves inclusion, not choice."""

    permission_classes = [IsStudent]
    throttle_scope = "vote"

    def post(self, request):
        ser = CastSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            receipt = services.cast_ballot(request.user, d["token"], d["code"], d["selection"])
        except services.VotingError as exc:
            log_event(request, "vote_rejected", reason=exc.message)
            return _voting_error(exc)
        log_event(request, "vote_cast")  # who voted is logged; the choice never is
        return Response({"receipt": receipt}, status=status.HTTP_201_CREATED)


class ReceiptVerifyView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "receipt"

    def post(self, request):
        ser = ReceiptSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ballot = services.verify_receipt(ser.validated_data["receipt"])
        if ballot is None:
            return Response({"valid": False})
        e = ballot.election
        return Response({
            "valid": True,
            "election": {"id": e.id, "title": e.title, "club_name": e.club.name,
                         "phase": e.phase, "results_visible": e.results_visible()},
            "fingerprint": ballot.receipt_hash[:16],
            "counted": True,
        })


class AdminElectionsView(APIView):
    """Admin oversight: election metadata only; ballots stay encrypted."""

    def get_permissions(self):
        from apps.accounts.permissions import IsAdminRole
        return [IsAdminRole()]

    def get(self, request):
        qs = Election.objects.select_related("club").order_by("-created_at")[:300]
        data = ElectionSummarySerializer(qs, many=True).data
        for row, e in zip(data, qs):
            row["invited"] = e.invites.exclude(status=Invite.Status.REVOKED).count()
            row["voted"] = e.invites.filter(status=Invite.Status.USED).count()
        return Response(data)
