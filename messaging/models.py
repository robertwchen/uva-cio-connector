from django.db import models
from accounts.models import UserProfile


class Conversation(models.Model):
    """Represents a one-on-one conversation between two users"""
    user1 = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='conversations_as_user1')
    user2 = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='conversations_as_user2')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Conversation: {self.user1.computing_id} <-> {self.user2.computing_id}"

    # meta data about this model
    # conversations are shown as the most recent first, as well as a unique combination of 2 users
    class Meta:
        ordering = ['-updated_at']
        unique_together = [['user1', 'user2']]


class Message(models.Model):
    """Represents an individual message within a conversation"""
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Message from {self.sender.computing_id} to {self.receiver.computing_id} - {self.timestamp}"

    class Meta:
        ordering = ['timestamp']
