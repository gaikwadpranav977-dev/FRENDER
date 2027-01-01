from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.db import transaction
import mimetypes

from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from PIL import Image

from .models import Call, Conversation, Message, MessageDeletion, MessageReaction


@login_required
def inbox_view(request):
    conversations = (
        Conversation.objects
        .filter(participants=request.user)
        .prefetch_related('participants', 'messages')
    )

    call_history = (
        Call.objects
        .filter(Q(caller=request.user) | Q(recipient=request.user))
        .select_related('caller', 'recipient', 'conversation')[:30]
    )

    return render(
        request,
        'messaging/inbox.html',
        {
            'conversations': conversations,
            'call_history': call_history,
        }
    )


@login_required
def conversation_view(request, conversation_id):
    conversation = get_object_or_404(
        Conversation,
        pk=conversation_id,
        participants=request.user
    )

    if request.method == 'POST':
        body = request.POST.get('body', '').strip()

        if body and len(body) <= 5000:
            Message.objects.create(
                conversation=conversation,
                sender=request.user,
                body=body
            )
            conversation.save()

        return redirect(
            'conversation',
            conversation_id=conversation.pk
        )

    messages = (
        conversation.messages
        .exclude(deletions__user=request.user)
        .select_related('sender', 'reply_to', 'reply_to__sender')
        .prefetch_related('reactions__user')
        .distinct()
    )

    unread_messages = list(
        messages.filter(is_read=False).exclude(sender=request.user)
    )

    if unread_messages:
        now = timezone.now()

        for message in unread_messages:
            message.is_read = True
            message.read_at = now
            if not message.delivered_at:
                message.delivered_at = now

        Message.objects.bulk_update(
            unread_messages,
            ['is_read', 'read_at', 'delivered_at']
        )

        channel_layer = get_channel_layer()

        for message in unread_messages:
            async_to_sync(channel_layer.group_send)(
                f'conversation_{conversation.pk}',
                {
                    'type': 'message_receipt',
                    'receipt': {
                        'message_id': message.pk,
                        'sender_id': message.sender_id,
                        'status': 'seen',
                    },
                }
            )

    other_participant = conversation.participants.exclude(
        pk=request.user.pk
    ).first()

    return render(
        request,
        'messaging/conversation.html',
        {
            'conversation': conversation,
            'messages': messages,
            'reaction_choices': MessageReaction.REACTION_CHOICES,
            'other_participant': other_participant,
        }
    )
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .models import Conversation


@login_required
@require_POST
def start_conversation_view(request, user_id):
    User = get_user_model()
    other_user = get_object_or_404(User, pk=user_id)

    if other_user == request.user:
        return redirect('explore')

    conversation = (
        Conversation.objects
        .filter(participants=request.user)
        .filter(participants=other_user)
        .annotate(participant_count=Count('participants'))
        .filter(participant_count=2)
        .first()
    )

    if conversation is None:
        conversation = Conversation.objects.create()
        conversation.participants.add(request.user, other_user)

    return redirect('conversation', conversation_id=conversation.pk)


@login_required
@require_POST
def upload_chat_image_view(request, conversation_id):
    conversation = get_object_or_404(
        Conversation,
        pk=conversation_id,
        participants=request.user
    )

    uploaded_image = request.FILES.get('image')
    body = request.POST.get('body', '').strip()

    if not uploaded_image:
        return JsonResponse(
            {'error': 'Please select an image.'},
            status=400
        )

    if uploaded_image.size > 10 * 1024 * 1024:
        return JsonResponse(
            {'error': 'Images must be 10 MB or smaller.'},
            status=400
        )

    try:
        uploaded_image.seek(0)
        with Image.open(uploaded_image) as image:
            if image.format not in ('JPEG', 'PNG', 'WEBP'):
                raise ValueError('Unsupported image format.')
            image.verify()
        uploaded_image.seek(0)
    except Exception:
        return JsonResponse(
            {'error': 'Please upload a valid JPG, PNG, or WEBP image.'},
            status=400
        )

    if len(body) > 5000:
        return JsonResponse(
            {'error': 'Message text is too long.'},
            status=400
        )

    is_view_once = request.POST.get('is_view_once') == 'true'
    reply_to_raw = request.POST.get('reply_to_id', '').strip()

    reply_to = None
    if reply_to_raw:
        if is_view_once:
            return JsonResponse(
                {'error': 'View Once photos cannot be sent as replies.'},
                status=400
            )

        try:
            reply_to_id = int(reply_to_raw)
        except (TypeError, ValueError):
            return JsonResponse(
                {'error': 'Invalid reply target.'},
                status=400
            )

        reply_to = Message.objects.filter(
            pk=reply_to_id,
            conversation=conversation,
            is_view_once=False
        ).select_related('sender').first()

        if not reply_to:
            return JsonResponse(
                {'error': 'That message cannot be replied to.'},
                status=400
            )

    message = Message.objects.create(
        conversation=conversation,
        sender=request.user,
        body=body,
        image=uploaded_image,
        is_view_once=is_view_once,
        reply_to=reply_to
    )

    conversation.save()

    reply_data = None
    if reply_to:
        reply_data = {
            'id': reply_to.pk,
            'sender_username': reply_to.sender.username,
            'body': reply_to.body[:180],
            'has_image': bool(reply_to.image),
        }

    message_data = {
        'id': message.pk,
        'sender_id': request.user.pk,
        'sender_username': request.user.username,
        'body': message.body,
        'reply_to': reply_data,
        'image_url': (
            None if message.is_view_once
            else reverse('chat_image', args=[message.pk])
        ),
        'is_view_once': message.is_view_once,
        'view_once_url': reverse('chat_image', args=[message.pk]),
        'viewed': False,
        'created_at': message.created_at.isoformat(),
    }

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'conversation_{conversation.pk}',
        {
            'type': 'chat_message',
            'message': message_data,
        }
    )

    return JsonResponse({
        'success': True,
        'message': message_data,
    })

@login_required
def chat_image_view(request, message_id):
    message = get_object_or_404(
        Message.objects.select_related('conversation', 'sender'),
        pk=message_id,
        conversation__participants=request.user
    )

    if message.is_unsent or not message.image:
        raise Http404("Image not found.")

    if message.is_view_once:
        # Only the recipient can open a view-once photo.
        if message.sender_id == request.user.pk:
            raise Http404("This photo can only be opened by its recipient.")

        # Atomic conditional update ensures only one successful opening.
        with transaction.atomic():
            opened = Message.objects.filter(
                pk=message.pk,
                is_view_once=True,
                viewed_at__isnull=True
            ).update(viewed_at=timezone.now())

        if not opened:
            return JsonResponse(
                {'error': 'This photo has already been opened.'},
                status=410
            )

        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'conversation_{message.conversation_id}',
            {
                'type': 'view_once_opened',
                'message_id': message.pk,
                'sender_id': message.sender_id,
            }
        )

    content_type = (
        mimetypes.guess_type(message.image.name)[0]
        or 'application/octet-stream'
    )

    response = FileResponse(
        message.image.open('rb'),
        content_type=content_type
    )
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
