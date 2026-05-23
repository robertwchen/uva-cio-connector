from django.urls import path
from . import views

app_name = "cios"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("cios/create/", views.CreateView.as_view(), name="create_cio"),
    path("cios/", views.CiosView.as_view(), name="cios"),
    path("cios/bookmarks/", views.BookmarksView.as_view(), name="bookmarks"),
    # Public events listing across all CIOs.
    path("cios/upcoming-events/", views.UpcomingEventsView.as_view(), name="upcoming_events"),
    path("cios/<int:pk>/", views.DetailView.as_view(), name="detail"),
    # Exec-only event actions live under the CIO detail route.
    path("cios/<int:pk>/events/add/", views.AddEventView.as_view(), name="add_event"),
    path("cios/<int:pk>/events/<int:event_pk>/edit/", views.EditEventView.as_view(), name="edit_event"),
    path("cios/events/<int:event_pk>/toggle-rsvp/", views.ToggleEventRSVPView.as_view(), name="toggle_event_rsvp"),
    path("cios/<int:pk>/edit/", views.EditView.as_view(), name="edit_cio"),
    path("cios/<int:pk>/toggle-favorite/", views.ToggleFavoriteView.as_view(), name="toggle_favorite"),
    path("cios/<int:pk>/join/", views.JoinCIOView.as_view(), name="join_cio"),
    path("cios/<int:pk>/cancel-join/", views.CancelJoinView.as_view(), name="cancel_join"),
    path("cios/<int:pk>/leave/", views.LeaveCIOView.as_view(), name="leave_cio"),
    path("cios/<int:pk>/requests/", views.ManageRequestsView.as_view(), name="manage_requests"),
    path("cios/<int:pk>/requests/<int:request_pk>/approve/", views.ApproveRequestView.as_view(), name="approve_request"),
    path("cios/<int:pk>/requests/<int:request_pk>/deny/", views.DenyRequestView.as_view(), name="deny_request"),
]