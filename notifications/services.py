from django.db import transaction

from .models import Notification


@transaction.atomic
def create_chat_notification(recipient_id, actor_id, actor_username, conversation_id):
    if not recipient_id or recipient_id == actor_id:
        return None

    notification = Notification.objects.create(
        recipient_id=recipient_id,
        actor_id=actor_id,
        kind=Notification.Kind.MESSAGE,
        message="sent you a message.",
        target_url=f"/messages/{conversation_id}/",
    )

    unread_count = Notification.objects.filter(
        recipient_id=recipient_id,
        is_read=False,
    ).count()

    return {
        "id": notification.pk,
        "kind": notification.kind,
        "actor_username": actor_username,
        "message": notification.message,
        "target_url": notification.target_url,
        "created_at": notification.created_at.isoformat(),
        "unread_count": unread_count,
    }
