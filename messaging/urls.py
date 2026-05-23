from django.urls import path
from . import views

app_name = "messaging"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("start/<int:user_profile_id>/", views.StartConversationView.as_view(), name="start"),
    path("<int:conversation_id>/", views.DetailView.as_view(), name="detail"),
    path("<int:conversation_id>/messages/new/", views.GetNewMessagesView.as_view(), name="get_new_messages"),
    path("<int:conversation_id>/messages/send/", views.SendMessageView.as_view(), name="send_message"),
]