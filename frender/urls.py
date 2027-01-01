from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from accounts.home_views import home
from accounts.intro_views import intro_view

urlpatterns = [
    path('', intro_view, name='intro'),
    path('home/', home, name='home'),
    path('accounts/', include('accounts.urls')),
    path('profile/', include('profiles.urls')),
    path('explore/', include('explore.urls')),
    path('messages/', include('messaging.urls')),
    path('notifications/', include('notifications.urls')),
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
