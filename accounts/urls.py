from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("computing_id/", views.AddComputingIdView.as_view(), name="add_computing_id"),
    path("profile/", views.MyProfileRedirectView.as_view(), name="profile"),
    path("profile/<str:computing_id>/", views.ProfileView.as_view(), name="profile_detail"),
    path("profile/<str:computing_id>/delete/", views.DeleteProfileView.as_view(), name="profile_delete"),
]