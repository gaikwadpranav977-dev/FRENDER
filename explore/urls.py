from django.urls import path
from . import views

urlpatterns = [
    path('', views.explore_view, name='explore'),
]
