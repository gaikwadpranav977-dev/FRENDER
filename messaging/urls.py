from django.urls import path
from . import views

urlpatterns = [
    path('', views.inbox_view, name='inbox'),
    path('start/<int:user_id>/', views.start_conversation_view, name='start_conversation'),
    path('<int:conversation_id>/', views.conversation_view, name='conversation'),
]
