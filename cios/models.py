from django.db import models

from accounts.models import UserProfile

def background_upload_path(instance, filename):
    # defines the s3 bucket path that keeps background photos for each CIO organized
    return f"{instance.id}/background/{filename}"


class CIO(models.Model):
    name = models.CharField(max_length=200)
    CATEGORY_CHOICES = [
        ("sports", "Sports/Game"),
        ("academic", "Academic"),
        ("creative", "Creative"),
        ("service", "Service"),
        ("professional", "Professional"),
        ("cultural", "Cultural"),
        ("competitive", "Competitive"),
        ("other", "Other"),
    ]
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, default="other")
    background = models.FileField(upload_to=background_upload_path, blank=True, null=True)
    description = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    social_links = models.TextField(blank=True)
    founded = models.PositiveIntegerField(null=True, blank=True)
    time_commitment = models.PositiveIntegerField(null=True, blank=True)
    dues = models.CharField(max_length=200, blank=True)
    application_process = models.TextField(blank=True)
    meeting_time = models.CharField(max_length=200, blank=True)
    meeting_location = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_cios',
    )

    def __str__(self):
        return self.name


# defines each exec member belonging to a newly-created CIO
class ExecMember(models.Model):
    cio = models.ForeignKey(CIO, on_delete=models.CASCADE, related_name='exec_members')
    role = models.CharField(max_length=200)
    can_edit = models.BooleanField(default=True)
    user_profile = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exec_roles',
    )

    def __str__(self):
        computing_id = self.user_profile.computing_id if self.user_profile else 'unknown'
        return f"{computing_id} ({self.role})"


class Favorite(models.Model):
    user_profile = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.CASCADE,
        related_name='favorites',
    )
    cio = models.ForeignKey(CIO, on_delete=models.CASCADE, related_name='favorited_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user_profile', 'cio')

    def __str__(self):
        return f"{self.user_profile.computing_id} bookmarked {self.cio.name}"


# Stores upcoming events posted by CIO execs.
class Event(models.Model):
    cio = models.ForeignKey(CIO, on_delete=models.CASCADE, related_name='events')
    title = models.CharField(max_length=200)
    event_date = models.DateField()
    event_time = models.TimeField(null=True, blank=True)
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_events',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('event_date', 'event_time', 'title')

    def __str__(self):
        return f"{self.cio.name}: {self.title} on {self.event_date}"


class EventRSVP(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='rsvps')
    user_profile = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.CASCADE,
        related_name='event_rsvps',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('event', 'user_profile')

    def __str__(self):
        return f"{self.user_profile.computing_id} RSVP'd to {self.event.title}"


def resume_upload_path(instance, filename):
    return f"join_requests/{instance.cio_id}/{instance.user_profile.computing_id}/{filename}"


class JoinRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('denied', 'Denied'),
    ]
    cio = models.ForeignKey(CIO, on_delete=models.CASCADE, related_name='join_requests')
    user_profile = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.CASCADE,
        related_name='join_requests',
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    deny_reason = models.TextField(blank=True)
    why_join = models.TextField(blank=True)
    resume = models.FileField(upload_to=resume_upload_path, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user_profile.computing_id} -> {self.cio.name} ({self.status})"


class Membership(models.Model):
    cio = models.ForeignKey(CIO, on_delete=models.CASCADE, related_name='members')
    user_profile = models.ForeignKey(
        UserProfile,
        to_field='computing_id',
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('cio', 'user_profile')

    def __str__(self):
        return f"{self.user_profile.computing_id} member of {self.cio.name}"
