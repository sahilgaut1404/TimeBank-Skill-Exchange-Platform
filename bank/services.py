"""All schedule mutations lock participant wallets in ascending user ID order."""

from datetime import timedelta
from django.db import transaction
from django.db.models import Q
from django.utils.timezone import now
from django.core.mail import send_mail
from rest_framework.exceptions import ValidationError, PermissionDenied
from django.shortcuts import get_object_or_404
from .models import Booking, Wallet, Slot, Entry, Offer, Review


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def allow(condition):
    if not condition:
        raise PermissionDenied()


def lock(*ids):
    return {
        w.user_id: w
        for w in Wallet.objects.select_for_update()
        .filter(user_id__in=ids)
        .order_by("user_id")
    }


def busy(ids, start, end):
    return Booking.objects.filter(
        Q(learner_id__in=ids) | Q(slot__offer__mentor_id__in=ids),
        status__in=["pending", "accepted"],
        slot__start__lt=end,
        slot__end__gt=start,
    ).exists()


@transaction.atomic
def publish(user, offer, start, minutes):
    lock(user.pk)
    offer = get_object_or_404(Offer, pk=offer, mentor=user, active=True)
    end = start + timedelta(minutes=minutes)
    require(start > now(), "Choose a future time.")
    require(
        not Slot.objects.filter(
            offer__mentor=user, active=True, start__lt=end, end__gt=start
        ).exists()
        and not busy([user.pk], start, end),
        "Your calendar already has a session at this time.",
    )
    return Slot.objects.create(offer=offer, start=start, end=end, minutes=minutes)


def entry(w, b, kind, change):
    w.available += change
    w.save(update_fields=["available", "reserved"])
    Entry.objects.create(user=w.user, booking=b, kind=kind, change=change)


def notify(b):
    recipients = [u.email for u in (b.learner, b.slot.offer.mentor) if u.email]
    message = f"{b.slot.offer.skill} · {b.slot.start.isoformat()} · {b.status}. Open My sessions for details."
    for email in recipients:
        transaction.on_commit(
            lambda address=email: send_mail(
                "TimeBank session update", message, None, [address], fail_silently=True
            )
        )


@transaction.atomic
def reserve(user, slot):
    mentor = get_object_or_404(Slot, pk=slot).offer.mentor_id
    require(user.pk != mentor, "You cannot book yourself.")
    wallets = lock(user.pk, mentor)
    s = get_object_or_404(Slot, pk=slot, active=True, offer__active=True)
    require(
        s.start > now() and not busy(wallets.keys(), s.start, s.end),
        "That time is unavailable or overlaps another booking.",
    )
    w = wallets[user.pk]
    require(w.available >= s.minutes, "Insufficient credits.")
    b = Booking.objects.create(slot=s, learner=user)
    w.reserved += s.minutes
    entry(w, b, "Reserved", -s.minutes)
    notify(b)
    return b


@transaction.atomic
def transition(user, pk, action, note=""):
    b = get_object_or_404(Booking, pk=pk)
    mentor = b.slot.offer.mentor_id
    allow(user.pk in (mentor, b.learner_id))
    wallets = lock(mentor, b.learner_id)
    b.refresh_from_db()
    teaching = user.pk == mentor
    w = wallets[b.learner_id]
    n = b.slot.minutes
    require(b.status in ("pending", "accepted"), "This session is closed.")
    if action in ("accept", "reject"):
        allow(teaching)
        require(b.status == "pending", "Already processed.")
    if action == "accept":
        require(b.slot.start > now(), "Request expired. Cancel to release credits.")
        b.status = "accepted"
        b.note = note
    elif action in ("cancel", "reject"):
        require(
            b.status == "pending" or b.slot.start > now(),
            "Started sessions cannot be cancelled.",
        )
        b.status = "cancelled" if action == "cancel" else "rejected"
        w.reserved -= n
        entry(w, b, "Released", n)
    elif action == "confirm":
        require(
            b.status == "accepted" and now() >= b.slot.end,
            "Confirm after the session ends.",
        )
        if teaching:
            b.mentor_ok = True
        else:
            b.learner_ok = True
        if b.mentor_ok and b.learner_ok:
            b.status = "completed"
            w.reserved -= n
            entry(w, b, "Settled", 0)
            entry(wallets[mentor], b, "Earned", n)
    else:
        raise ValidationError("Unknown action.")
    b.save()
    notify(b)
    return b


@transaction.atomic
def review(user, booking, **data):
    lock(user.pk)
    b = get_object_or_404(Booking, pk=booking, learner=user, status="completed")
    require(not hasattr(b, "review"), "Already reviewed.")
    return Review.objects.create(booking=b, **data)
