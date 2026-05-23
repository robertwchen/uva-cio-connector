from django.urls import path
from . import views

app_name = "admin_panel"

urlpatterns = [
    path("", views.UserAdminDashboardView.as_view(), name="dashboard"),
    path("users/<str:computing_id>/change-role/", views.ChangeUserRoleView.as_view(), name="change_user_role"),
    path("users/<str:computing_id>/add-exec/", views.AddExecMembershipView.as_view(), name="add_exec_membership"),
    path("users/<str:computing_id>/remove-exec/<int:exec_pk>/", views.RemoveExecMembershipView.as_view(), name="remove_exec_membership"),
]
