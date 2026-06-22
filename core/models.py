from django.db import models
from django.contrib.auth.models import User
import uuid


class Profile(models.Model):
    ROLE_CHOICES = [
        ('user', 'User'),
        ('admin', 'Admin'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='user')

    def __str__(self):
        return f'{self.user.username} — {self.role}'


class TextEntry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='entries')
    original_text = models.TextField()
    summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Quality flag (feature 2)
    quality_flag = models.BooleanField(default=False)
    flag_reason = models.CharField(max_length=255, blank=True)

    # Bookmark (feature 4)
    is_bookmarked = models.BooleanField(default=False)

    # Multi-language (feature 5)
    target_language = models.CharField(max_length=20, default='Bengali')

    # Share (feature 8)
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    is_public = models.BooleanField(default=False)

    # NEW: Trust Awareness (feature added)
    trust_score = models.IntegerField(default=0)
    trust_label = models.CharField(max_length=10, default='')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} @ {self.created_at:%Y-%m-%d %H:%M}'