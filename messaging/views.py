from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .models import Call, Conversation, Message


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

    messages = conversation.messages.select_related('sender')

    messages.filter(is_read=False).exclude(
        sender=request.user
    ).update(is_read=True)

    other_participant = conversation.participants.exclude(
        pk=request.user.pk
    ).first()

    return render(
        request,
        'messaging/conversation.html',
        {
            'conversation': conversation,
            'messages': messages,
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
