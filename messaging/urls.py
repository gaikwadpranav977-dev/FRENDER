from django.urls import path
from . import views

urlpatterns = [
    path('', views.inbox_view, name='inbox'),
    path('start/<int:user_id>/', views.start_conversation_view, name='start_conversation'),
    path('<int:conversation_id>/upload-image/', views.upload_chat_image_view, name='upload_chat_image'),
    path('image/<int:message_id>/', views.chat_image_view, name='chat_image'),
    path('<int:conversation_id>/', views.conversation_view, name='conversation'),
]
