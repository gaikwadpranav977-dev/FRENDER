from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Notification
from .services import create_chat_notification


User = get_user_model()


class NotificationServiceTests(TestCase):
    def setUp(self):
        self.sender = User.objects.create_user(
            username="sender",
            password="test-password-123",
        )
        self.recipient = User.objects.create_user(
            username="recipient",
            password="test-password-123",
        )

    def test_chat_notification_is_created_for_recipient(self):
        result = create_chat_notification(
            recipient_id=self.recipient.pk,
            actor_id=self.sender.pk,
            actor_username=self.sender.username,
            conversation_id=42,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["kind"], Notification.Kind.MESSAGE)
        self.assertEqual(result["actor_username"], "sender")
        self.assertEqual(result["target_url"], "/messages/42/")
        self.assertEqual(result["unread_count"], 1)

        notification = Notification.objects.get(pk=result["id"])
        self.assertEqual(notification.recipient, self.recipient)
        self.assertEqual(notification.actor, self.sender)
        self.assertFalse(notification.is_read)

    def test_chat_notification_does_not_notify_sender(self):
        result = create_chat_notification(
            recipient_id=self.sender.pk,
            actor_id=self.sender.pk,
            actor_username=self.sender.username,
            conversation_id=42,
        )

        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_unread_count_includes_existing_notifications(self):
        create_chat_notification(
            recipient_id=self.recipient.pk,
            actor_id=self.sender.pk,
            actor_username=self.sender.username,
            conversation_id=42,
        )
        result = create_chat_notification(
            recipient_id=self.recipient.pk,
            actor_id=self.sender.pk,
            actor_username=self.sender.username,
            conversation_id=42,
        )

        self.assertEqual(result["unread_count"], 2)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.recipient,
                is_read=False,
            ).count(),
            2,
        )


class NotificationViewTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_user(
            username="actor",
            password="test-password-123",
        )
        self.recipient = User.objects.create_user(
            username="recipient",
            password="test-password-123",
        )
        self.other_user = User.objects.create_user(
            username="other",
            password="test-password-123",
        )
        self.notification = Notification.objects.create(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.MESSAGE,
            message="sent you a message.",
            target_url="/messages/42/",
        )

    def test_notification_page_requires_login(self):
        response = self.client.get(reverse("notifications"))
        self.assertEqual(response.status_code, 302)

    def test_notification_page_shows_only_current_users_notifications(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("notifications"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "actor")
        self.assertEqual(response.context["unread_count"], 1)

    def test_user_can_mark_own_notification_as_read(self):
        self.client.force_login(self.recipient)
        response = self.client.post(
            reverse(
                "notification_read",
                args=[self.notification.pk],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["unread_count"], 0)

        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_user_cannot_mark_another_users_notification_as_read(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            reverse(
                "notification_read",
                args=[self.notification.pk],
            )
        )

        self.assertEqual(response.status_code, 404)
        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_read)

    def test_user_can_mark_all_notifications_as_read(self):
        Notification.objects.create(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.LIKE,
            message="liked your post.",
        )

        self.client.force_login(self.recipient)
        response = self.client.post(reverse("notifications_read_all"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["unread_count"], 0)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.recipient,
                is_read=False,
            ).count(),
            0,
        )
