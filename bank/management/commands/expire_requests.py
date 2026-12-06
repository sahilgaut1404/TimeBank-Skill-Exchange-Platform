from django.core.management.base import BaseCommand
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError
from bank.models import Booking
from bank.services import transition


class Command(BaseCommand):
    help = "Release credits held by unanswered requests when the slot starts."

    def handle(self, **kwargs):
        count = 0
        for b in Booking.objects.filter(
            status="pending", slot__start__lte=now()
        ).select_related("learner"):
            try:
                transition(b.learner, b.pk, "cancel")
                count += 1
            except ValidationError:
                # Another worker or participant may have closed the same request.
                if Booking.objects.filter(pk=b.pk, status="pending").exists():
                    raise
        self.stdout.write(f"Expired {count} requests")
