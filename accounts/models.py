from django.db import models
from django.contrib.auth.models import User


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('standard_user', 'Standard User'),
        ('club_exec', 'Club Executive'),
        ('user_admin', 'User Administrator'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='userprofile')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    computing_id = models.CharField(max_length=50, unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='standard_user')

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.computing_id})"
