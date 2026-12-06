from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Wallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    bio = models.CharField(max_length=300, blank=True)
    college = models.CharField(max_length=100, blank=True)
    available = models.PositiveIntegerField(default=60)
    reserved = models.PositiveIntegerField(default=0)


class Offer(models.Model):
    mentor = models.ForeignKey(User, on_delete=models.CASCADE)
    skill = models.CharField(max_length=60)
    category = models.CharField(max_length=40)
    level = models.CharField(
        max_length=20,
        choices=[(x, x) for x in ("Beginner", "Intermediate", "Advanced")],
    )
    description = models.CharField(max_length=240)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.skill


class Slot(models.Model):
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="slots")
    start = models.DateTimeField(db_index=True)
    minutes = models.PositiveSmallIntegerField(
        choices=[(n, str(n)) for n in (15, 30, 45, 60)]
    )
    end = models.DateTimeField()
    active = models.BooleanField(default=True)


class Booking(models.Model):
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT)
    learner = models.ForeignKey(User, on_delete=models.PROTECT)
    status = models.CharField(max_length=12, default="pending")
    mentor_ok = models.BooleanField(default=False)
    learner_ok = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=models.Q(status__in=["pending", "accepted", "completed"]),
                name="one_live_booking",
            )
        ]


class Entry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, null=True)
    kind = models.CharField(max_length=24)
    change = models.IntegerField()
    created = models.DateTimeField(auto_now_add=True)


class Review(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=300, blank=True)


@receiver(post_save, sender=User)
def welcome(sender, instance, created, raw, **kwargs):
    if created and not raw:
        Wallet.objects.create(user=instance)
        Entry.objects.create(user=instance, kind="Welcome", change=60)
