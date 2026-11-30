from django.urls import path

from apps.accounts import views as a
from apps.elections import views as e

urlpatterns = [
    # Auth
    path("auth/csrf/", a.CsrfView.as_view()),
    path("auth/login/", a.LoginView.as_view()),
    path("auth/logout/", a.LogoutView.as_view()),
    path("auth/me/", a.MeView.as_view()),
    path("auth/register/", a.RegisterView.as_view()),
    path("auth/password/change/", a.PasswordChangeView.as_view()),
    path("auth/password/reset/", a.PasswordResetRequestView.as_view()),
    path("auth/password/reset/confirm/", a.PasswordResetConfirmView.as_view()),
    # Club
    path("club/members/", a.ClubMembersView.as_view()),
    path("club/members/<int:pk>/", a.ClubMemberDetailView.as_view()),
    path("club/elections/", e.ClubElectionListView.as_view()),
    path("club/elections/<int:pk>/", e.ClubElectionDetailView.as_view()),
    path("club/elections/<int:pk>/publish/", e.PublishView.as_view()),
    path("club/elections/<int:pk>/close/", e.CloseView.as_view()),
    path("club/elections/<int:pk>/release/", e.ReleaseResultsView.as_view()),
    path("club/elections/<int:pk>/invites/", e.InviteListView.as_view()),
    path("club/elections/<int:pk>/invites/<int:invite_id>/<str:action>/",
         e.InviteActionView.as_view()),
    # Shared
    path("elections/<int:pk>/results/", e.ResultsView.as_view()),
    path("notifications/", e.NotificationListView.as_view()),
    path("notifications/read/", e.NotificationReadView.as_view()),
    path("notifications/<int:pk>/read/", e.NotificationReadView.as_view()),
    path("receipts/verify/", e.ReceiptVerifyView.as_view()),
    # Student
    path("me/elections/", e.MyElectionsView.as_view()),
    path("me/clubs/", e.MyClubsView.as_view()),
    path("vote/lookup/", e.VoteLookupView.as_view()),
    path("vote/verify/", e.VoteVerifyView.as_view()),
    path("vote/cast/", e.VoteCastView.as_view()),
    # Admin
    path("admin/stats/", a.AdminStatsView.as_view()),
    path("admin/users/", a.AdminUsersView.as_view()),
    path("admin/users/<int:pk>/", a.AdminUserDetailView.as_view()),
    path("admin/users/<int:pk>/unlock/", a.AdminUnlockView.as_view()),
    path("admin/audit/", a.AdminAuditView.as_view()),
    path("admin/lockouts/", a.AdminLockoutsView.as_view()),
    path("admin/elections/", e.AdminElectionsView.as_view()),
]
