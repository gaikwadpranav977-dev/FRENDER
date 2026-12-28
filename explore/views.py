from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from profiles.models import Profile


@login_required
def explore_view(request):
    query = request.GET.get('q', '').strip()

    creators = Profile.objects.filter(
        is_private=False
    ).exclude(
        user=request.user
    ).select_related('user').order_by('-created_at')

    if query:
        creators = creators.filter(
            Q(display_name__icontains=query) |
            Q(user__username__icontains=query) |
            Q(bio__icontains=query)
        )

    return render(
        request,
        'explore/explore.html',
        {
            'creators': creators,
            'query': query,
        }
    )
