"""Business logic for issuing credentials, casting ballots and tallying.

Everything that changes voting state runs inside a database transaction with
row-level locks, so two concurrent requests with the same invite cannot both
succeed (double-vote / race-condition protection).
"""
from __future__ import annotations

from collections import Counter

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import crypto
from .models import Ballot, Election, Invite, Notification


class VotingError(Exception):
    """A user-facing, deliberately generic voting failure."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


# ---------------------------------------------------------------------------
# Invitations
# ---------------------------------------------------------------------------

def invite_link(token: str) -> str:
    # The token is placed in the URL *fragment* (#...), which browsers never send
    # to the server or leak through the Referer header.
    return f"{settings.FRONTEND_URL}/vote#t={token}"


def issue_invite(election: Election, user) -> tuple[Invite, str, str]:
    """Create (or re-issue) a single-use credential for one eligible member.

    Returns (invite, plaintext_token, plaintext_code). Plaintext values are only
    handed to the notification/e-mail and are never stored unencrypted.
    """
    token = crypto.new_invite_token()
    code = crypto.new_invite_code()
    invite, created = Invite.objects.get_or_create(
        election=election, user=user,
        defaults={
            "token_hash": crypto.keyed_hash(token),
            "code_hash": crypto.keyed_hash(crypto.normalize_code(code)),
        },
    )
    if not created:
        if invite.status == Invite.Status.USED:
            raise VotingError("This member has already voted.")
        invite.token_hash = crypto.keyed_hash(token)
        invite.code_hash = crypto.keyed_hash(crypto.normalize_code(code))
        invite.status = Invite.Status.PENDING
        invite.code_attempts = 0
    invite.sent_at = timezone.now()
    invite.save()

    # Older notifications for this election now hold a dead credential.
    Notification.objects.filter(
        user=user, election=election, kind=Notification.Kind.INVITE, expired=False
    ).update(expired=True, secret_ciphertext="")

    Notification.objects.create(
        user=user, election=election, kind=Notification.Kind.INVITE,
        title=f"Vote: {election.title}",
        body=f"{election.club.name} invited you to vote. Closes {timezone.localtime(election.ends_at):%b %d, %I:%M %p}.",
        secret_ciphertext=crypto.encrypt_json({"token": token, "code": code}),
    )
    send_mail(
        subject=f"[VoteSafe] Your ballot for {election.title}",
        message=(
            f"Hi {user.full_name},\n\n{election.club.name} invited you to vote in "
            f"\"{election.title}\".\n\nLink: {invite_link(token)}\nCode: {code}\n\n"
            "The link only works when you are signed in to your own account, and it "
            "expires as soon as you vote. Never share your code.\n"
        ),
        from_email=None, recipient_list=[user.email], fail_silently=True,
    )
    return invite, token, code


def expire_invite_notifications(invite: Invite) -> None:
    Notification.objects.filter(
        user_id=invite.user_id, election_id=invite.election_id,
        kind=Notification.Kind.INVITE, expired=False,
    ).update(expired=True, secret_ciphertext="")


# ---------------------------------------------------------------------------
# Credential check + casting
# ---------------------------------------------------------------------------

def _locked_invite_for(user, token: str) -> Invite:
    """Fetch the invite for this token with a row lock. The invite must belong to
    the signed-in user, so a forwarded link is useless to anyone else."""
    token_hash = crypto.keyed_hash(token or "")
    invite = (
        Invite.objects.select_for_update()
        .select_related("election", "election__club")
        .filter(token_hash=token_hash)
        .first()
    )
    if invite is None or invite.user_id != user.id:
        raise VotingError("This voting link is invalid or has expired.", status=404)
    return invite


def _check_code(invite: Invite, code: str) -> None:
    if invite.status == Invite.Status.USED:
        raise VotingError("You have already voted in this election.", status=409)
    if invite.status in (Invite.Status.LOCKED, Invite.Status.REVOKED):
        raise VotingError("This voting link is no longer active. Ask the club for a new one.", 403)
    if not invite.election.is_open:
        raise VotingError("Voting is not open for this election.", status=403)

    expected = invite.code_hash
    supplied = crypto.keyed_hash(crypto.normalize_code(code or ""))
    if not crypto.constant_time_equals(expected, supplied):
        invite.code_attempts += 1
        if invite.code_attempts >= settings.INVITE_MAX_CODE_ATTEMPTS:
            invite.status = Invite.Status.LOCKED
            expire_invite_notifications(invite)
        invite.save(update_fields=["code_attempts", "status"])
        remaining = max(settings.INVITE_MAX_CODE_ATTEMPTS - invite.code_attempts, 0)
        raise VotingError(f"Incorrect code. {remaining} attempt(s) left.", status=400)


def verify_credentials(user, token: str, code: str) -> Election:
    # The failed-attempt counter must be committed even when the check fails,
    # so the error is captured inside the transaction and raised after commit.
    error = None
    with transaction.atomic():
        invite = _locked_invite_for(user, token)
        try:
            _check_code(invite, code)
        except VotingError as exc:
            error = exc
    if error:
        raise error
    return invite.election


def validate_selection(election: Election, selection) -> list[int]:
    if not isinstance(selection, list) or not all(isinstance(x, int) for x in selection):
        raise VotingError("Malformed ballot.")
    if len(selection) != len(set(selection)):
        raise VotingError("Each option can only be chosen once.")
    valid_ids = set(election.options.values_list("id", flat=True))
    if not set(selection) <= valid_ids:
        raise VotingError("Ballot contains an unknown option.")
    n = len(selection)
    if election.method in (Election.Method.PLURALITY, Election.Method.YES_NO):
        if n != 1:
            raise VotingError("Choose exactly one option.")
    elif election.method == Election.Method.APPROVAL:
        if not 1 <= n <= election.max_choices:
            raise VotingError(f"Choose between 1 and {election.max_choices} options.")
    elif election.method == Election.Method.RANKED:
        if n < 1:
            raise VotingError("Rank at least one option.")
    return selection


def cast_ballot(user, token: str, code: str, selection) -> str:
    """Atomically: verify credential, store encrypted anonymous ballot, burn the
    invite. Returns the plaintext receipt (shown once, stored only as a hash)."""
    error = None
    receipt = ""
    with transaction.atomic():
        invite = _locked_invite_for(user, token)  # SELECT ... FOR UPDATE
        try:
            _check_code(invite, code)
            election = invite.election
            clean = validate_selection(election, selection)
            receipt = crypto.new_receipt()
            try:
                with transaction.atomic():
                    Ballot.objects.create(
                        election=election,
                        ciphertext=crypto.encrypt_json({"v": 1, "sel": clean}),
                        receipt_hash=crypto.keyed_hash(receipt),
                    )
            except IntegrityError as exc:  # astronomically unlikely receipt collision
                raise VotingError("Please try again.") from exc
            invite.status = Invite.Status.USED
            invite.used_at = timezone.now()
            invite.save(update_fields=["status", "used_at"])
            expire_invite_notifications(invite)
        except VotingError as exc:
            error = exc
    if error:
        raise error
    return receipt


def verify_receipt(receipt: str) -> Ballot | None:
    receipt_hash = crypto.keyed_hash(crypto.normalize_receipt(receipt or ""))
    return Ballot.objects.select_related("election", "election__club").filter(
        receipt_hash=receipt_hash
    ).first()


# ---------------------------------------------------------------------------
# Tally
# ---------------------------------------------------------------------------

def _selections(election: Election) -> list[list[int]]:
    out = []
    for ciphertext in election.ballots.values_list("ciphertext", flat=True):
        out.append(crypto.decrypt_json(ciphertext)["sel"])
    return out


def tally(election: Election) -> dict:
    options = list(election.options.all())
    ids = [o.id for o in options]
    ballots = _selections(election)
    total = len(ballots)
    eligible = election.invites.exclude(status=Invite.Status.REVOKED).count()
    rounds: list[dict] = []

    if election.method == Election.Method.RANKED:
        counts, rounds = _instant_runoff(ids, ballots)
    else:
        counter = Counter(oid for sel in ballots for oid in sel)
        counts = {oid: counter.get(oid, 0) for oid in ids}

    denominator = total if total else 1
    top = max(counts.values(), default=0)
    winners = [oid for oid, c in counts.items() if c == top and top > 0]
    return {
        "method": election.method,
        "total_ballots": total,
        "eligible": eligible,
        "turnout_pct": round(100 * total / eligible, 1) if eligible else 0.0,
        "options": [
            {
                "id": o.id,
                "label": o.label,
                "votes": counts.get(o.id, 0),
                "pct": round(100 * counts.get(o.id, 0) / denominator, 1),
            }
            for o in options
        ],
        "winner_ids": winners,
        "rounds": rounds,
        "receipts": sorted(election.ballots.values_list("receipt_hash", flat=True)),
    }


def _instant_runoff(ids: list[int], ballots: list[list[int]]):
    remaining = list(ids)
    rounds = []
    first_round_counts = None
    while remaining:
        counts = {oid: 0 for oid in remaining}
        for ranking in ballots:
            for oid in ranking:
                if oid in counts:
                    counts[oid] += 1
                    break
        if first_round_counts is None:
            first_round_counts = dict(counts)
        active = sum(counts.values())
        leader = max(counts.values(), default=0)
        round_info = {"round": len(rounds) + 1, "counts": counts, "eliminated": []}
        if active == 0 or leader * 2 > active or len(remaining) == 1:
            rounds.append(round_info)
            return counts, rounds
        low = min(counts.values())
        losers = [oid for oid, c in counts.items() if c == low]
        if len(losers) == len(remaining):  # complete tie
            rounds.append(round_info)
            return counts, rounds
        round_info["eliminated"] = losers
        rounds.append(round_info)
        remaining = [oid for oid in remaining if oid not in losers]
    return first_round_counts or {}, rounds
