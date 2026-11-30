"""Role-based access control (OWASP A01 Broken Access Control).

Every API view declares which role may call it. Object-level checks (e.g. "is
this the club that owns the election?") are done in the views' querysets, so a
user can never even *look up* another club's or student's records.
"""
from rest_framework.permissions import BasePermission


class _RolePermission(BasePermission):
    role: str = ""
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role == self.role)


class IsStudent(_RolePermission):
    role = "student"


class IsClub(_RolePermission):
    role = "club"

    def has_permission(self, request, view):
        return super().has_permission(request, view) and hasattr(request.user, "club")


class IsAdminRole(_RolePermission):
    role = "admin"
