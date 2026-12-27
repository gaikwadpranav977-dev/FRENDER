from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes
from django.core.mail import send_mail
from django.urls import reverse
from django.conf import settings
from .forms import FRENDERRegistrationForm

User = get_user_model()


def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = FRENDERRegistrationForm(request.POST)

        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)

            verification_url = request.build_absolute_uri(
                reverse('verify_email', kwargs={
                    'uidb64': uid,
                    'token': token
                })
            )

            send_mail(
                'Verify your FRENDER account',
                f'Welcome to FRENDER!\n\n'
                f'Please verify your email address using this link:\n\n'
                f'{verification_url}\n\n'
                f'If you did not create this account, you can ignore this email.',
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False,
            )

            return redirect('verification_pending')
    else:
        form = FRENDERRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def verification_pending(request):
    return render(request, 'accounts/verification_pending.html')


def verify_email(request, uidb64, token):
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=['is_active'])

        return render(request, 'accounts/email_verified.html')

    return render(request, 'accounts/verification_failed.html')


@login_required
def account_view(request):
    return render(request, 'accounts/account.html')
from django.shortcuts import render, redirect
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.urls import reverse
from django.conf import settings

from .verification_forms import ResendVerificationForm

User = get_user_model()


def resend_verification_view(request):
    if request.method == 'POST':
        form = ResendVerificationForm(request.POST)

        if form.is_valid():
            email = form.cleaned_data['email'].strip()

            user = User.objects.filter(
                email__iexact=email,
                is_active=False
            ).first()

            if user:
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                token = default_token_generator.make_token(user)

                verification_url = request.build_absolute_uri(
                    reverse('verify_email', kwargs={
                        'uidb64': uid,
                        'token': token
                    })
                )

                send_mail(
                    'Verify your FRENDER account',
                    f'Please verify your FRENDER account using this link:\n\n'
                    f'{verification_url}',
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                    fail_silently=False,
                )

            return redirect('resend_verification_done')
    else:
        form = ResendVerificationForm()

    return render(
        request,
        'accounts/resend_verification.html',
        {'form': form}
    )


def resend_verification_done(request):
    return render(request, 'accounts/resend_verification_done.html')
