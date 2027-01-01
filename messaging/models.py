import uuid
from django.conf import settings
from django.db import models


class Conversation(models.Model):
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='frender_conversations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"Conversation {self.pk}"


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='frender_messages'
    )
    body = models.TextField(max_length=5000, blank=True)
    reply_to = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='replies'
    )
    image = models.ImageField(upload_to='chat_images/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    is_view_once = models.BooleanField(default=False)
    viewed_at = models.DateTimeField(null=True, blank=True)
    is_edited = models.BooleanField(default=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_unsent = models.BooleanField(default=False)
    unsent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Message from {self.sender.username}"


class MessageDeletion(models.Model):
    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name='deletions'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='deleted_chat_messages'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['message', 'user'],
                name='unique_message_deletion_per_user'
            )
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"Message {self.message_id} deleted for {self.user_id}"

class Call(models.Model):
    class CallType(models.TextChoices):
        AUDIO = 'audio', 'Voice'
        VIDEO = 'video', 'Video'

    class Status(models.TextChoices):
        RINGING = 'ringing', 'Ringing'
        ANSWERED = 'answered', 'Answered'
        COMPLETED = 'completed', 'Completed'
        REJECTED = 'rejected', 'Rejected'
        MISSED = 'missed', 'Missed'
        FAILED = 'failed', 'Failed'
        CANCELLED = 'cancelled', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='calls'
    )
    caller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='calls_made'
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='calls_received'
    )
    call_type = models.CharField(
        max_length=10,
        choices=CallType.choices
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.RINGING
    )
    started_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    duration = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f'{self.get_call_type_display()} call ({self.status})'

class MessageReaction(models.Model):
    REACTION_CHOICES = [
        ('\u2764\ufe0f', 'Love'),
        ('\U0001f602', 'Laugh'),
        ('\U0001f62e', 'Wow'),
        ('\U0001f622', 'Sad'),
        ('\U0001f44d', 'Like'),
        ('\U0001f525', 'Fire'),
    ]

    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name='reactions'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='frender_message_reactions'
    )
    emoji = models.CharField(max_length=8, choices=REACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['message', 'user'],
                name='unique_user_message_reaction'
            )
        ]
        ordering = ['created_at']

    def __str__(self):
        return f'{self.user.username}: {self.emoji}'
