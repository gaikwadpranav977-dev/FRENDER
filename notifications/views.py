from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from .models import Notification


@login_required
def notification_list(request):
    notifications = (
        Notification.objects
        .filter(recipient=request.user)
        .select_related("actor")[:100]
    )
    unread_count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    return render(request, "notifications/list.html", {
        "notifications": notifications,
        "unread_count": unread_count,
    })


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(
        Notification,
        pk=notification_id,
        recipient=request.user,
    )
    notification.is_read = True
    notification.save(update_fields=["is_read"])

    return JsonResponse({
        "success": True,
        "unread_count": Notification.objects.filter(
            recipient=request.user, is_read=False
        ).count(),
        "target_url": notification.target_url,
    })


@login_required
@require_POST
def mark_all_notifications_read(request):
    Notification.objects.filter(
        recipient=request.user, is_read=False
    ).update(is_read=True)

    return JsonResponse({
        "success": True,
        "unread_count": 0,
    })
