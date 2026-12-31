from django.contrib import admin
from .models import Call, Conversation, Message

admin.site.register(Conversation)
admin.site.register(Message)
admin.site.register(Call)
