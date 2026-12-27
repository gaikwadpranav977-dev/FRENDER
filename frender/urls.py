from django.contrib import admin
from django.urls import path, include
from accounts.home_views import home
from accounts.intro_views import intro_view

urlpatterns = [
    path('', intro_view, name='intro'),
    path('home/', home, name='home'),
    path('accounts/', include('accounts.urls')),
    path('admin/', admin.site.urls),
]
