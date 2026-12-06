from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core import mail
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError, PermissionDenied
from . import services as ops
from .models import Booking, Offer, Entry, Wallet


class Fixture:
    def setUp(self):
        self.m, self.l, self.third = [
            User.objects.create_user(x) for x in ("mentor", "learner", "third")
        ]
        self.o = Offer.objects.create(
            mentor=self.m,
            skill="Piano",
            category="Music",
            level="Beginner",
            description="Basics",
        )
        self.t = now() + timedelta(days=1)
        self.s = ops.publish(self.m, self.o.pk, self.t, 45)

    def balance(self, user):
        w = Wallet.objects.get(user=user)
        return w.available, w.reserved


class Flow(Fixture, TestCase):
    def test_expire(self):
        from django.core.management import call_command

        ops.reserve(self.l, self.s.pk)
        with patch(
            "bank.management.commands.expire_requests.now", return_value=self.s.end
        ):
            call_command("expire_requests")
        self.assertEqual(self.balance(self.l), (60, 0))

    def test_signup_activation(self):
        self.client.post(
            "/signup/",
            dict(
                username="sahil",
                email="sahil@example.org",
                password1="TestNew!2945",
                password2="TestNew!2945",
            ),
        )
        u = User.objects.get(username="sahil")
        self.assertFalse(u.is_active)
        self.client.get(mail.outbox[0].body.split("testserver")[1])
        u.refresh_from_db()
        self.assertTrue(u.is_active)
        self.assertEqual(self.balance(u), (60, 0))

    def test_login_required(self):
        self.assertEqual(self.client.get("/api/offers/").status_code, 403)

    def test_api(self):
        self.client.force_login(self.l)
        self.assertContains(self.client.get("/"), "app.js")
        self.assertEqual(
            self.client.get("/api/offers/").json()[0]["slots"][0]["minutes"], 45
        )
        r = self.client.post("/api/sessions/", {"slot": self.s.pk})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.get("/api/profile/").json()["reserved"], 45)
        self.assertEqual(
            self.client.get("/api/sessions/").json()[0]["status"], "pending"
        )
        self.assertEqual(self.client.get("/api/offers/").json()[0]["slots"], [])
        self.assertEqual(
            self.client.delete(f"/api/offers/{self.o.pk}/").status_code, 404
        )

    def test_settlement_and_review(self):
        b = ops.reserve(self.l, self.s.pk)
        ops.transition(self.m, b.pk, "accept")
        with self.assertRaises(ValidationError):
            ops.transition(self.l, b.pk, "confirm")
        with patch("bank.services.now", return_value=self.s.end):
            ops.transition(self.l, b.pk, "confirm")
            self.assertEqual(self.balance(self.l), (15, 45))
            ops.transition(self.m, b.pk, "confirm")
            with self.assertRaises(ValidationError):
                ops.transition(self.m, b.pk, "confirm")
        self.assertEqual(self.balance(self.l), (15, 0))
        self.assertEqual(self.balance(self.m), (105, 0))
        ops.review(self.l, b.pk, rating=5)
        with self.assertRaises(ValidationError):
            ops.review(self.l, b.pk, rating=4)
        self.client.force_login(self.l)
        self.assertEqual(self.client.get("/api/offers/").json()[0]["rating"], 5)

    def test_refunds_and_permissions(self):
        b = ops.reserve(self.l, self.s.pk)
        with self.assertRaises(PermissionDenied):
            ops.transition(self.third, b.pk, "cancel")
        with self.assertRaises(PermissionDenied):
            ops.transition(self.l, b.pk, "accept")
        ops.transition(self.m, b.pk, "reject")
        self.assertEqual(self.balance(self.l), (60, 0))
        b = ops.reserve(self.l, self.s.pk)
        ops.transition(self.l, b.pk, "cancel")
        self.assertEqual(self.balance(self.l), (60, 0))

    def test_conflict(self):
        with self.assertRaises(ValidationError):
            ops.reserve(self.m, self.s.pk)
        ops.reserve(self.l, self.s.pk)
        with self.assertRaises(ValidationError):
            ops.reserve(self.third, self.s.pk)
        with self.assertRaises(ValidationError):
            ops.publish(self.m, self.o.pk, self.t, 15)

    def test_overspend(self):
        ops.reserve(self.l, self.s.pk)
        other = ops.publish(self.m, self.o.pk, self.s.end, 30)
        with self.assertRaises(ValidationError):
            ops.reserve(self.l, other.pk)
        self.assertEqual(self.balance(self.l), (15, 45))

    def test_rollback(self):
        with patch.object(Entry.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                ops.reserve(self.l, self.s.pk)
        self.assertFalse(Booking.objects.exists())
        self.assertEqual(self.balance(self.l), (60, 0))


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class Race(Fixture, TransactionTestCase):
    def test_one_winner(self):
        barrier = Barrier(2)

        def attempt(user):
            try:
                barrier.wait(timeout=10)
                ops.reserve(user, self.s.pk)
                return True
            except ValidationError:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt, [self.l, self.third])), 1)
        self.assertEqual(Booking.objects.count(), 1)
        self.assertEqual(sum(self.balance(u)[1] for u in (self.l, self.third)), 45)
