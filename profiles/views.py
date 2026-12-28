from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect

from .models import Profile
from .forms import ProfileUpdateForm


@login_required
def profile_view(request):
    profile, created = Profile.objects.get_or_create(
        user=request.user
    )

    return render(
        request,
        'profiles/profile.html',
        {'profile': profile}
    )


@login_required
def edit_profile_view(request):
    profile, created = Profile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':
        form = ProfileUpdateForm(
            request.POST,
            request.FILES,
            instance=profile
        )

        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Your FRENDER profile has been updated.'
            )
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        'profiles/edit_profile.html',
        {'form': form, 'profile': profile}
    )
