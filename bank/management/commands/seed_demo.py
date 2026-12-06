from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils.timezone import localtime
from bank.models import Offer
from bank.services import publish


class Command(BaseCommand):
    help = "Create local demo accounts and future availability."

    def handle(self, **kwargs):
        if not settings.DEBUG:
            raise CommandError("Demo data requires DEBUG=1.")
        rows = [
            (
                "sahil",
                "Python basics",
                "Code",
                "Build a tiny expense tracker with loops, lists and dictionaries.",
            ),
            (
                "neha",
                "Street photography",
                "Photography",
                "Practice framing, natural light and composition with your phone.",
            ),
            (
                "arjun",
                "Guitar chords",
                "Music",
                "Play four open chords and learn your first strumming pattern.",
            ),
            (
                "isha",
                "Interface design",
                "Design",
                "Turn a rough sketch into a clickable mobile prototype in Figma.",
            ),
            (
                "kabir",
                "SQL for beginners",
                "Code",
                "Write joins and group sales data to answer business questions.",
            ),
            (
                "tara",
                "Spoken French",
                "Languages",
                "Practise greetings and ordering food in a Paris café.",
            ),
            (
                "dev",
                "Video editing",
                "Design",
                "Cut a short travel reel and sync transitions to your soundtrack.",
            ),
        ]
        for i, (name, skill, cat, desc) in enumerate(rows):
            u, new = User.objects.get_or_create(username=name)
            if new:
                u.set_password("LearnTogether!42")
                u.save()
            elif not u.check_password("LearnTogether!42"):
                continue
            o, _ = Offer.objects.get_or_create(
                mentor=u,
                skill=skill,
                defaults=dict(
                    category=cat,
                    description=desc,
                    level="Intermediate" if i in (1, 3) else "Beginner",
                ),
            )
            if o.active and not o.slots.filter(start__gt=localtime()).exists():
                for d in (1, 3):
                    publish(
                        u,
                        o.pk,
                        (localtime() + timedelta(days=d)).replace(
                            hour=11 + i, minute=0, second=0, microsecond=0
                        ),
                        [30, 45, 60][i % 3],
                    )
        self.stdout.write("Demo ready. Sign in as sahil or neha with LearnTogether!42")
