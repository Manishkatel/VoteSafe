from django.contrib import admin

from .models import Ballot, Election, Invite, Notification, Option


class OptionInline(admin.TabularInline):
    model = Option
    extra = 0


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    list_display = ("title", "club", "method", "status", "starts_at", "ends_at")
    inlines = [OptionInline]


@admin.register(Invite)
class InviteAdmin(admin.ModelAdmin):
    list_display = ("election", "user", "status", "code_attempts", "used_at")
    readonly_fields = ("token_hash", "code_hash")


@admin.register(Ballot)
class BallotAdmin(admin.ModelAdmin):
    """Ballots are shown as ciphertext only."""
    list_display = ("id", "election")
    readonly_fields = ("id", "election", "ciphertext", "receipt_hash")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False  # counted ballots can never be removed, even by a superuser


admin.site.register(Notification)
