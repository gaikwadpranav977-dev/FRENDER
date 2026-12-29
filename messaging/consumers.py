import uuid

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db.models import Q
from django.utils import timezone

from .models import Call, Conversation, Message


@database_sync_to_async
def user_can_access_conversation(conversation_id, user):
    return Conversation.objects.filter(
        pk=conversation_id,
        participants=user
    ).exists()


@database_sync_to_async
def save_chat_message(conversation_id, user, body):
    conversation = Conversation.objects.get(
        pk=conversation_id,
        participants=user
    )
    message = Message.objects.create(
        conversation=conversation,
        sender=user,
        body=body
    )
    conversation.updated_at = timezone.now()
    conversation.save(update_fields=['updated_at'])

    return {
        'id': message.pk,
        'sender_id': user.pk,
        'sender_username': user.username,
        'body': message.body,
        'created_at': message.created_at.isoformat(),
    }


@database_sync_to_async
def create_call_record(conversation_id, caller, call_type):
    conversation = Conversation.objects.filter(
        pk=conversation_id,
        participants=caller
    ).first()

    if not conversation:
        return None

    recipient = conversation.participants.exclude(
        pk=caller.pk
    ).first()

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
        call = Call.objects.get(
            pk=call_id,
            conversation_id=conversation_id
        )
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
                if user.pk == call.caller_id
                else Call.Status.MISSED
            )
        else:
            return False
    else:
        return False

    call.ended_at = now
    call.save(update_fields=['status', 'ended_at', 'duration'])
    return True


class ChatConsumer(AsyncJsonWebsocketConsumer):

    async def connect(self):
        user = self.scope['user']

        if not user.is_authenticated:
            await self.close(code=4401)
            return

        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']

        if not await user_can_access_conversation(self.conversation_id, user):
            await self.close(code=4403)
            return

        self.group_name = f'conversation_{self.conversation_id}'

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )

    async def receive_json(self, content, **kwargs):
        action_type = content.get('type')
        user = self.scope['user']

        if action_type == 'chat_message':
            body = content.get('body', '')

            if not isinstance(body, str):
                return

            body = body.strip()

            if not body or len(body) > 5000:
                await self.send_json({
                    'type': 'error',
                    'message': 'Message must contain 1–5000 characters.'
                })
                return

            message_data = await save_chat_message(
                self.conversation_id,
                user,
                body
            )

            await self.channel_layer.group_send(
                self.group_name,
                {
                    'type': 'chat_message',
                    'message': message_data,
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
                call_type = signal.get('call_type')
                call_data = await create_call_record(
                    self.conversation_id,
                    user,
                    call_type
                )
                if not call_data:
                    return
                signal = {**signal, **call_data}

            elif action in ('accept', 'reject', 'end', 'missed'):
                call_id = signal.get('call_id')
                if not call_id or not await update_call_record(
                    call_id,
                    self.conversation_id,
                    user,
                    action
                ):
                    return

            else:
                call_id = signal.get('call_id')
                if not call_id:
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

    async def chat_message(self, event):
        await self.send_json({
            'type': 'message',
            'message': event['message'],
        })

    async def call_signal(self, event):
        await self.send_json({
            'type': 'call_signal',
            'signal': event['signal'],
        })
