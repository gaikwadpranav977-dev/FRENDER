import uuid

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone
from django.db import transaction
from .models import Call, Conversation, Message, MessageDeletion, MessageReaction
from notifications.services import create_chat_notification
@database_sync_to_async
def user_can_access_conversation(conversation_id, user):
    return Conversation.objects.filter(
        pk=conversation_id, participants=user
    ).exists()


@database_sync_to_async
def get_other_participant_id(conversation_id, user):
    conversation = Conversation.objects.filter(
        pk=conversation_id, participants=user
    ).first()
    if not conversation:
        return None
    return conversation.participants.exclude(pk=user.pk).values_list(
        'pk', flat=True
    ).first()


@database_sync_to_async
def save_chat_message(conversation_id, user, body, reply_to_id=None):
    conversation = Conversation.objects.get(
        pk=conversation_id, participants=user
    )

    reply_to = None
    if reply_to_id is not None:
        if type(reply_to_id) is not int or reply_to_id < 1:
            return {'error': 'Invalid reply target.'}

        reply_to = Message.objects.filter(
            pk=reply_to_id,
            conversation=conversation,
            is_view_once=False,
            is_unsent=False
        ).select_related('sender').first()

        if not reply_to:
            return {
                'error': 'That message cannot be replied to.'
            }

    message = Message.objects.create(
        conversation=conversation,
        sender=user,
        body=body,
        reply_to=reply_to
    )

    conversation.updated_at = timezone.now()
    conversation.save(update_fields=['updated_at'])

    reply_data = None
    if reply_to:
        reply_data = {
            'id': reply_to.pk,
            'sender_username': reply_to.sender.username,
            'body': reply_to.body[:180],
            'has_image': bool(reply_to.image),
        }

    return {
        'id': message.pk,
        'sender_id': user.pk,
        'sender_username': user.username,
        'body': message.body,
        'reply_to': reply_data,
        'created_at': message.created_at.isoformat(),
    }


@database_sync_to_async
def create_call_record(conversation_id, caller, call_type):
    conversation = Conversation.objects.filter(
        pk=conversation_id, participants=caller
    ).first()
    if not conversation:
        return None
    recipient = conversation.participants.exclude(pk=caller.pk).first()
    if not recipient or call_type not in ('audio', 'video'):
        return None
    call = Call.objects.create(
        id=uuid.uuid4(),
        conversation=conversation,
        caller=caller,
        recipient=recipient,
        call_type=call_type,
        status=Call.Status.RINGING,
    )
    return {
        'call_id': str(call.pk),
        'caller_id': caller.pk,
        'recipient_id': recipient.pk,
    }


@database_sync_to_async
def update_call_record(call_id, conversation_id, user, action):
    try:
        call = Call.objects.get(pk=call_id, conversation_id=conversation_id)
    except (Call.DoesNotExist, ValueError, TypeError):
        return False

    if user.pk not in (call.caller_id, call.recipient_id):
        return False

    now = timezone.now()

    if action == 'accept':
        if user.pk != call.recipient_id or call.status != Call.Status.RINGING:
            return False
        call.status = Call.Status.ANSWERED
        call.answered_at = now
        call.save(update_fields=['status', 'answered_at'])
        return True

    if action == 'reject':
        if user.pk != call.recipient_id or call.status != Call.Status.RINGING:
            return False
        call.status = Call.Status.REJECTED
    elif action == 'missed':
        if user.pk != call.caller_id or call.status != Call.Status.RINGING:
            return False
        call.status = Call.Status.MISSED
    elif action == 'end':
        if call.status == Call.Status.ANSWERED:
            call.status = Call.Status.COMPLETED
            if call.answered_at:
                call.duration = max(
                    0, int((now - call.answered_at).total_seconds())
                )
        elif call.status == Call.Status.RINGING:
            call.status = (
                Call.Status.CANCELLED
                if user.pk == call.caller_id else Call.Status.MISSED
            )
        else:
            return False
    else:
        return False

    call.ended_at = now
    call.save(update_fields=['status', 'ended_at', 'duration'])
    return True


@database_sync_to_async
def mark_message_delivered(message_id, conversation_id, recipient_id):
    message = Message.objects.filter(
        pk=message_id,
        conversation_id=conversation_id
    ).exclude(sender_id=recipient_id).first()

    if not message:
        return None

    now = timezone.now()
    if not message.delivered_at:
        message.delivered_at = now
        message.save(update_fields=['delivered_at'])

    return {
        'message_id': message.pk,
        'sender_id': message.sender_id,
        'status': 'seen' if message.is_read else 'delivered',
    }


@database_sync_to_async
def mark_message_read(message_id, conversation_id, reader_id):
    message = Message.objects.filter(
        pk=message_id,
        conversation_id=conversation_id
    ).exclude(sender_id=reader_id).first()

    if not message:
        return None

    now = timezone.now()
    fields = []

    if not message.delivered_at:
        message.delivered_at = now
        fields.append('delivered_at')

    if not message.is_read:
        message.is_read = True
        message.read_at = now
        fields.extend(['is_read', 'read_at'])

    if fields:
        message.save(update_fields=fields)

    return {
        'message_id': message.pk,
        'sender_id': message.sender_id,
        'status': 'seen',
    }


@database_sync_to_async
def mark_conversation_read(conversation_id, reader_id):
    messages = list(
        Message.objects.filter(
            conversation_id=conversation_id,
            is_read=False
        ).exclude(sender_id=reader_id)
    )

    now = timezone.now()
    receipts = []

    for message in messages:
        message.is_read = True
        message.read_at = now
        if not message.delivered_at:
            message.delivered_at = now

        receipts.append({
            'message_id': message.pk,
            'sender_id': message.sender_id,
            'status': 'seen',
        })

    if messages:
        Message.objects.bulk_update(
            messages, ['is_read', 'read_at', 'delivered_at']
        )

    return receipts



@database_sync_to_async
def toggle_message_reaction(message_id, conversation_id, user, emoji):
    allowed_emojis = {choice[0] for choice in MessageReaction.REACTION_CHOICES}

    if emoji not in allowed_emojis:
        return None

    with transaction.atomic():
        message = Message.objects.filter(
            pk=message_id,
            conversation_id=conversation_id,
            is_view_once=False,
            is_unsent=False
        ).first()

        if not message:
            return None

        reaction = MessageReaction.objects.filter(
            message=message,
            user=user
        ).first()

        if reaction and reaction.emoji == emoji:
            reaction.delete()
        elif reaction:
            reaction.emoji = emoji
            reaction.save(update_fields=['emoji'])
        else:
            MessageReaction.objects.create(
                message=message,
                user=user,
                emoji=emoji
            )

        reactions = list(
            MessageReaction.objects.filter(message=message)
            .select_related('user')
            .order_by('created_at')
        )

        return {
            'message_id': message.pk,
            'reactions': [
                {
                    'user_id': item.user_id,
                    'username': item.user.username,
                    'emoji': item.emoji,
                }
                for item in reactions
            ]
        }
@database_sync_to_async
def edit_chat_message(message_id, conversation_id, user, body):
    if not isinstance(body, str):
        return {'error': 'Invalid message text.'}

    body = body.strip()
    if not body or len(body) > 5000:
        return {'error': 'Edited message must contain 1–5000 characters.'}

    message = Message.objects.filter(
        pk=message_id,
        conversation_id=conversation_id,
        sender=user,
        is_unsent=False,
        is_view_once=False,
    ).first()

    if not message or message.image:
        return {'error': 'This message cannot be edited.'}

    message.body = body
    message.is_edited = True
    message.edited_at = timezone.now()
    message.save(update_fields=['body', 'is_edited', 'edited_at'])

    return {
        'message_id': message.pk,
        'body': message.body,
        'edited_at': message.edited_at.isoformat(),
        'sender_id': message.sender_id,
    }


@database_sync_to_async
def unsend_chat_message(message_id, conversation_id, user):
    message = Message.objects.filter(
        pk=message_id,
        conversation_id=conversation_id,
        sender=user,
        is_unsent=False,
    ).first()

    if not message:
        return {'error': 'This message cannot be unsent.'}

    image_name = message.image.name if message.image else None
    image_storage = message.image.storage if message.image else None

    message.is_unsent = True
    message.unsent_at = timezone.now()
    message.body = ''
    message.image = None
    message.save(
        update_fields=['is_unsent', 'unsent_at', 'body', 'image']
    )

    if image_name and image_storage:
        try:
            image_storage.delete(image_name)
        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                'Could not remove image file for unsent message %s',
                message.pk,
            )

    return {
        'message_id': message.pk,
        'sender_id': message.sender_id,
    }


@database_sync_to_async
def delete_chat_message_for_user(message_id, conversation_id, user):
    message = Message.objects.filter(
        pk=message_id,
        conversation_id=conversation_id,
    ).first()

    if not message:
        return {'error': 'Message not found.'}

    MessageDeletion.objects.get_or_create(
        message=message,
        user=user,
    )

    return {'message_id': message.pk, 'user_id': user.pk}


class ChatConsumer(AsyncJsonWebsocketConsumer):
    # Local-development presence tracker; one set per connected user.
    active_connections = {}

    async def connect(self):
        user = self.scope['user']
        if not user.is_authenticated:
            await self.close(code=4401)
            return

        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        if not await user_can_access_conversation(self.conversation_id, user):
            await self.close(code=4403)
            return

        self.user_id = user.pk
        self.other_user_id = await get_other_participant_id(
            self.conversation_id, user
        )
        self.group_name = f'conversation_{self.conversation_id}'
        self.user_group_name = f'user_{self.user_id}'

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.channel_layer.group_add(self.user_group_name, self.channel_name)
        await self.accept()

        connections = self.active_connections.setdefault(self.user_id, set())
        was_online = bool(connections)
        connections.add(self.channel_name)

        peer_online = bool(
            self.other_user_id in self.active_connections
            and self.active_connections[self.other_user_id]
        )
        await self.send_json({
            'type': 'presence',
            'user_id': self.other_user_id,
            'online': peer_online,
        })

        if not was_online:
            await self.channel_layer.group_send(
                self.group_name,
                {
                    'type': 'presence_update',
                    'user_id': self.user_id,
                    'online': True,
                }
            )

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name, self.channel_name
            )
        if hasattr(self, 'user_group_name'):
            await self.channel_layer.group_discard(
                self.user_group_name, self.channel_name
            )

        if hasattr(self, 'user_id'):
            connections = self.active_connections.get(self.user_id, set())
            connections.discard(self.channel_name)
            if not connections:
                self.active_connections.pop(self.user_id, None)
                if hasattr(self, 'group_name'):
                    await self.channel_layer.group_send(
                        self.group_name,
                        {
                            'type': 'presence_update',
                            'user_id': self.user_id,
                            'online': False,
                        }
                    )

    async def receive_json(self, content, **kwargs):
        action_type = content.get('type')
        user = self.scope['user']

        if action_type == 'message_delivered':
            message_id = content.get('message_id')
            if not isinstance(message_id, int):
                return

            receipt = await mark_message_delivered(
                message_id, self.conversation_id, user.pk
            )
            if receipt:
                await self.channel_layer.group_send(
                    self.group_name,
                    {'type': 'message_receipt', 'receipt': receipt}
                )
            return

        if action_type == 'message_read':
            message_id = content.get('message_id')
            if not isinstance(message_id, int):
                return

            receipt = await mark_message_read(
                message_id, self.conversation_id, user.pk
            )
            if receipt:
                await self.channel_layer.group_send(
                    self.group_name,
                    {'type': 'message_receipt', 'receipt': receipt}
                )
            return

        if action_type == 'mark_conversation_read':
            receipts = await mark_conversation_read(
                self.conversation_id, user.pk
            )
            for receipt in receipts:
                await self.channel_layer.group_send(
                    self.group_name,
                    {'type': 'message_receipt', 'receipt': receipt}
                )
            return
        if action_type == 'message_edit':
            message_id = content.get('message_id')
            body = content.get('body')
            if type(message_id) is not int or not isinstance(body, str):
                return

            result = await edit_chat_message(
                message_id, self.conversation_id, user, body
            )
            if result.get('error'):
                await self.send_json({
                    'type': 'error',
                    'message': result['error'],
                })
                return

            await self.channel_layer.group_send(
                self.group_name,
                {'type': 'message_edited', 'message': result}
            )
            return

        if action_type == 'message_unsend':
            message_id = content.get('message_id')
            if type(message_id) is not int:
                return

            result = await unsend_chat_message(
                message_id, self.conversation_id, user
            )
            if result.get('error'):
                await self.send_json({
                    'type': 'error',
                    'message': result['error'],
                })
                return

            await self.channel_layer.group_send(
                self.group_name,
                {'type': 'message_unsent', 'message': result}
            )
            return

        if action_type == 'message_delete_for_me':
            message_id = content.get('message_id')
            if type(message_id) is not int:
                return

            result = await delete_chat_message_for_user(
                message_id, self.conversation_id, user
            )
            if result.get('error'):
                await self.send_json({
                    'type': 'error',
                    'message': result['error'],
                })
                return

            await self.channel_layer.group_send(
                self.user_group_name,
                {
                    'type': 'message_deleted_for_me',
                    'message_id': result['message_id'],
                }
            )
            return

        if action_type == 'message_reaction':
            message_id = content.get('message_id')
            emoji = content.get('emoji')

            if type(message_id) is not int or not isinstance(emoji, str):
                return

            reaction_data = await toggle_message_reaction(
                message_id,
                self.conversation_id,
                user,
                emoji
            )

            if reaction_data:
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        'type': 'reaction_update',
                        'reaction': reaction_data,
                    }
                )
            return
        if action_type == 'chat_message':
            body = content.get('body', '')
            if not isinstance(body, str):
                return
            body = body.strip()
            if not body or len(body) > 5000:
                await self.send_json({
                    'type': 'error',
                    'message': 'Message must contain 1â€“5000 characters.'
                })
                return

            reply_to_id = content.get('reply_to_id')
            message_data = await save_chat_message(
                self.conversation_id, user, body, reply_to_id
            )

            if message_data.get('error'):
                await self.send_json({
                    'type': 'error',
                    'message': message_data['error']
                })
                return

            await self.channel_layer.group_send(
                self.group_name,
                {'type': 'chat_message', 'message': message_data}
            )

            notification = await database_sync_to_async(
                create_chat_notification
            )(
                recipient_id=self.other_user_id,
                actor_id=user.pk,
                actor_username=user.username,
                conversation_id=self.conversation_id,
            )

            if notification:
                await self.channel_layer.group_send(
                    f"notifications_{self.other_user_id}",
                    {
                        "type": "notification_created",
                        "notification": notification,
                        "unread_count": notification["unread_count"],
                    },
                )
            return

        if action_type == 'typing':
            await self.channel_layer.group_send(
                self.group_name,
                {
                    'type': 'typing_update',
                    'user_id': self.user_id,
                    'is_typing': bool(content.get('is_typing')),
                }
            )
            return

        if action_type == 'call_signal':
            signal = content.get('signal')
            if not isinstance(signal, dict):
                return

            action = signal.get('action')
            allowed_actions = {
                'invite', 'accept', 'reject', 'offer',
                'answer', 'ice_candidate', 'end', 'missed'
            }
            if action not in allowed_actions:
                return

            if action == 'invite':
                call_data = await create_call_record(
                    self.conversation_id, user, signal.get('call_type')
                )
                if not call_data:
                    return
                signal = {**signal, **call_data}
            elif action in ('accept', 'reject', 'end', 'missed'):
                call_id = signal.get('call_id')
                if not call_id or not await update_call_record(
                    call_id, self.conversation_id, user, action
                ):
                    return
            elif not signal.get('call_id'):
                return

            await self.channel_layer.group_send(
                self.group_name,
                {
                    'type': 'call_signal',
                    'signal': {
                        **signal,
                        'sender_id': user.pk,
                        'sender_username': user.username,
                    }
                }
            )

    async def message_edited(self, event):
        await self.send_json({
            'type': 'message_edited',
            'message': event['message'],
        })

    async def message_unsent(self, event):
        await self.send_json({
            'type': 'message_unsent',
            'message': event['message'],
        })

    async def message_deleted_for_me(self, event):
        await self.send_json({
            'type': 'message_deleted_for_me',
            'message_id': event['message_id'],
        })

    async def chat_message(self, event):
        await self.send_json({
            'type': 'message', 'message': event['message']
        })

    async def reaction_update(self, event):
        await self.send_json({
            'type': 'reaction_update',
            'reaction': event['reaction'],
        })
    async def message_receipt(self, event):
        await self.send_json({
            'type': 'message_receipt',
            'receipt': event['receipt'],
        })

    async def view_once_opened(self, event):
        await self.send_json({
            'type': 'view_once_opened',
            'message_id': event['message_id'],
            'sender_id': event['sender_id'],
        })
    async def call_signal(self, event):
        await self.send_json({
            'type': 'call_signal', 'signal': event['signal']
        })

    async def typing_update(self, event):
        await self.send_json({
            'type': 'typing',
            'user_id': event['user_id'],
            'is_typing': event['is_typing'],
        })

    async def presence_update(self, event):
        await self.send_json({
            'type': 'presence',
            'user_id': event['user_id'],
            'online': event['online'],
        })
