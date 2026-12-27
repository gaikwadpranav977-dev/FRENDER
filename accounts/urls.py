from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(
        template_name='accounts/login.html'
    ), name='login'),

    path('register/', views.register_view, name='register'),

    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    path('account/', views.account_view, name='account'),

    path('verification-pending/', views.verification_pending,
         name='verification_pending'),

    path('verify/<uidb64>/<token>/', views.verify_email,
         name='verify_email'),

    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='accounts/password_reset.html',
        email_template_name='accounts/password_reset_email.html',
        subject_template_name='accounts/password_reset_subject.txt',
        success_url='/accounts/password-reset/done/'
    ), name='password_reset'),

    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html'
    ), name='password_reset_done'),

    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='accounts/password_reset_confirm.html'
    ), name='password_reset_confirm'),

    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html'
    ), name='password_reset_complete'),

    path('resend-verification/', views.resend_verification_view, name='resend_verification'),
    path('resend-verification/done/', views.resend_verification_done, name='resend_verification_done'),
]


