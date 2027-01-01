from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import Notification


@database_sync_to_async
def get_unread_notification_count(user_id):
    return Notification.objects.filter(
        recipient_id=user_id,
        is_read=False,
    ).count()


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close(code=4401)
            return

        self.user_group_name = f"notifications_{user.pk}"
        await self.channel_layer.group_add(
            self.user_group_name, self.channel_name
        )
        await self.accept()

        count = await get_unread_notification_count(user.pk)
        await self.send_json({
            "type": "unread_count",
            "count": count,
        })

    async def disconnect(self, close_code):
        if hasattr(self, "user_group_name"):
            await self.channel_layer.group_discard(
                self.user_group_name, self.channel_name
            )

    async def notification_created(self, event):
        await self.send_json({
            "type": "notification_created",
            "notification": event["notification"],
            "unread_count": event["unread_count"],
        })
