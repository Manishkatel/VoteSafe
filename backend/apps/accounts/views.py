from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.audit.utils import client_ip, log_event

from . import security
from .models import Club, LoginThrottle, Membership, User
from .permissions import IsAdminRole, IsClub
from .serializers import (
    AddMemberSerializer, AdminCreateUserSerializer, AdminUserSerializer, LoginSerializer,
    MemberSerializer, PasswordChangeSerializer, PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer, RegisterSerializer, UserSerializer,
)

GENERIC_LOGIN_ERROR = "Invalid e-mail, password or role."


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Sets the CSRF cookie so the SPA can echo it back in X-CSRFToken."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"ok": True})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].strip().lower()
        password = ser.validated_data["password"]
        role = ser.validated_data["role"]
        ip = client_ip(request)

        wait = security.lockout_remaining(email, ip)
        if wait:
            log_event(request, "login_blocked", email=email)
            minutes = max(1, round(wait / 60))
            return Response(
                {"detail": f"Too many failed attempts. Try again in {minutes} minute(s).",
                 "retry_after": wait},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(wait)},
            )

        # ModelBackend hashes a dummy password for unknown users, so response
        # time does not reveal whether the account exists.
        user = authenticate(request, email=email, password=password)
        if user is None or user.role != role:
            locked = security.register_failure(email, ip)
            log_event(request, "login_failed", actor=None, email=email, role=role)
            if locked:
                log_event(request, "account_locked", actor=None, email=email,
                          minutes=settings.LOGIN_LOCKOUT_MINUTES)
            return Response({"detail": GENERIC_LOGIN_ERROR}, status=status.HTTP_401_UNAUTHORIZED)

        login(request, user)  # rotates the session id (prevents session fixation)
        request.session.set_expiry(
            int(timedelta(days=14).total_seconds()) if ser.validated_data["remember"] else 0
        )
        security.register_success(email)
        log_event(request, "login_success", actor=user)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        log_event(request, "logout")
        logout(request)  # flushes the server-side session
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "register"

    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        is_club = data["role"] == User.Role.CLUB
        message = (
            "Club account created. An admin must approve it before you can sign in."
            if is_club else "Account created. You can sign in now."
        )
        if User.objects.filter(email__iexact=data["email"]).exists():
            # Same response as success: do not reveal which e-mails are registered.
            log_event(request, "register_duplicate", email=data["email"])
            return Response({"detail": message}, status=status.HTTP_201_CREATED)
        with transaction.atomic():
            user = User.objects.create_user(
                email=data["email"], password=data["password"], full_name=data["full_name"],
                role=data["role"],
                # Clubs can run elections, so they start disabled until an admin approves.
                is_active=not is_club,
            )
            if is_club:
                Club.objects.create(account=user, name=data["club_name"],
                                    description=data.get("club_description", ""))
        log_event(request, "register", actor=user, role=user.role,
                  pending_approval=is_club)
        return Response({"detail": message}, status=status.HTTP_201_CREATED)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = PasswordChangeSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        request.user.set_password(ser.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)  # other sessions are invalidated
        log_event(request, "password_changed")
        return Response({"detail": "Password updated."})


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        ser = PasswordResetRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.FRONTEND_URL}/reset#uid={uid}&token={token}"
            send_mail(
                "[VoteSafe] Reset your password",
                f"Use this link within {settings.PASSWORD_RESET_TIMEOUT // 3600} hours:\n{link}\n"
                "If you did not ask for this, ignore this e-mail.",
                None, [user.email], fail_silently=True,
            )
            log_event(request, "password_reset_requested", actor=user)
        # Identical response either way (no account enumeration).
        return Response({"detail": "If that account exists, a reset link has been sent."})


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        ser = PasswordResetConfirmSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            pk = int(force_str(urlsafe_base64_decode(ser.validated_data["uid"])))
            user = User.objects.get(pk=pk, is_active=True)
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            user = None
        if user is None or not default_token_generator.check_token(
            user, ser.validated_data["token"]
        ):
            return Response({"detail": "This reset link is invalid or has expired."},
                            status=status.HTTP_400_BAD_REQUEST)
        from django.contrib.auth.password_validation import validate_password
        validate_password(ser.validated_data["new_password"], user)
        user.set_password(ser.validated_data["new_password"])
        user.save(update_fields=["password"])  # also invalidates the token
        security.register_success(user.email)
        log_event(request, "password_reset_done", actor=user)
        return Response({"detail": "Password updated. You can sign in now."})


# ---------------------------------------------------------------------------
# Club roster
# ---------------------------------------------------------------------------

class ClubMembersView(APIView):
    permission_classes = [IsClub]

    def get(self, request):
        club = request.user.club
        members = club.memberships.select_related("user").order_by("user__full_name")
        return Response({
            "club": {"id": club.id, "name": club.name, "description": club.description},
            "members": MemberSerializer(members, many=True).data,
        })

    def post(self, request):
        ser = AddMemberSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].strip().lower()
        student = User.objects.filter(
            email__iexact=email, role=User.Role.STUDENT, is_active=True
        ).first()
        if student is None:
            return Response({"email": ["No active student account with that e-mail."]},
                            status=status.HTTP_400_BAD_REQUEST)
        membership, created = Membership.objects.get_or_create(
            club=request.user.club, user=student,
            defaults={"is_voting_member": ser.validated_data["is_voting_member"]},
        )
        if not created:
            return Response({"email": ["Already a member."]}, status=status.HTTP_400_BAD_REQUEST)
        log_event(request, "member_added", member=student.id)
        return Response(MemberSerializer(membership).data, status=status.HTTP_201_CREATED)


class ClubMemberDetailView(APIView):
    permission_classes = [IsClub]

    def _get(self, request, pk):
        # Scoped to the caller's own club: other clubs' rows are simply not found.
        return generics.get_object_or_404(Membership, pk=pk, club=request.user.club)

    def patch(self, request, pk):
        membership = self._get(request, pk)
        value = request.data.get("is_voting_member")
        if not isinstance(value, bool):
            return Response({"is_voting_member": ["Must be true or false."]}, status=400)
        membership.is_voting_member = value
        membership.save(update_fields=["is_voting_member"])
        return Response(MemberSerializer(membership).data)

    def delete(self, request, pk):
        membership = self._get(request, pk)
        log_event(request, "member_removed", member=membership.user_id)
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Administration
# ---------------------------------------------------------------------------

def _locked_emails() -> set[str]:
    rows = LoginThrottle.objects.filter(key__startswith="email:", locked_until__gt=timezone.now())
    return {row.key.split(":", 1)[1] for row in rows}


class AdminStatsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        from apps.elections.models import Ballot, Election

        since = timezone.now() - timedelta(hours=24)
        roles = dict(User.objects.values_list("role").annotate(n=Count("id")))
        return Response({
            "users": roles,
            "clubs": Club.objects.count(),
            "elections": Election.objects.count(),
            "ballots": Ballot.objects.count(),
            "failed_logins_24h": AuditLog.objects.filter(
                action="login_failed", created_at__gte=since).count(),
            "lockouts_24h": AuditLog.objects.filter(
                action="account_locked", created_at__gte=since).count(),
            "locked_now": LoginThrottle.objects.filter(locked_until__gt=timezone.now()).count(),
        })


class AdminUsersView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = User.objects.select_related("club").order_by("role", "full_name")
        role = request.query_params.get("role")
        if role in User.Role.values:
            qs = qs.filter(role=role)
        q = (request.query_params.get("q") or "")[:100]
        if q:
            # ORM -> parameterised SQL; the search text is never concatenated into SQL.
            qs = qs.filter(Q(email__icontains=q) | Q(full_name__icontains=q))
        ser = AdminUserSerializer(qs[:500], many=True, context={"locked_emails": _locked_emails()})
        return Response(ser.data)

    def post(self, request):
        ser = AdminCreateUserSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        log_event(request, "user_created", target=user.id, role=user.role)
        return Response(AdminUserSerializer(user).data, status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        user = generics.get_object_or_404(User, pk=pk)
        if user == request.user:
            return Response({"detail": "You cannot change your own account here."}, status=400)
        value = request.data.get("is_active")
        if not isinstance(value, bool):
            return Response({"is_active": ["Must be true or false."]}, status=400)
        user.is_active = value
        user.save(update_fields=["is_active"])
        log_event(request, "user_activated" if value else "user_deactivated", target=user.id)
        return Response(AdminUserSerializer(user, context={"locked_emails": _locked_emails()}).data)


class AdminUnlockView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        user = generics.get_object_or_404(User, pk=pk)
        security.unlock(user.email)
        log_event(request, "account_unlocked", target=user.id)
        return Response({"detail": "Unlocked."})


class AdminAuditView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = AuditLog.objects.select_related("actor")
        action = request.query_params.get("action")
        if action:
            qs = qs.filter(action=action[:60])
        rows = [
            {
                "id": e.id, "at": e.created_at, "action": e.action, "ip": e.ip_address,
                "actor": e.actor.email if e.actor else None, "detail": e.detail,
            }
            for e in qs[:300]
        ]
        actions = sorted(AuditLog.objects.values_list("action", flat=True).distinct())
        return Response({"events": rows, "actions": actions})


class AdminLockoutsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        rows = LoginThrottle.objects.filter(failures__gt=0).order_by("-last_failure_at")[:200]
        return Response([
            {"key": r.key, "failures": r.failures, "last_failure_at": r.last_failure_at,
             "locked_until": r.locked_until, "locked": r.is_locked()}
            for r in rows
        ])

    def delete(self, request):
        key = str(request.query_params.get("key", ""))[:200]
        LoginThrottle.objects.filter(key=key).delete()
        log_event(request, "lockout_cleared", key=key)
        return Response(status=status.HTTP_204_NO_CONTENT)
