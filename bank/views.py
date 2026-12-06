from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q, Prefetch
from django.shortcuts import redirect, render, get_object_or_404
from django.utils.timezone import now
from rest_framework import serializers as s
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Wallet, Offer, Slot, Booking, Review
from . import services as ops


class Signup(UserCreationForm):
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email already registered.")
        return email


def signup(request):
    form = Signup(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            u = form.save(commit=False)
            u.is_active = False
            u.save()
            link = request.build_absolute_uri(
                f"/activate/{u.pk}/{default_token_generator.make_token(u)}/"
            )
            send_mail("Activate TimeBank", link, None, [u.email])
        return render(
            request,
            "auth.html",
            {
                "title": "Check your email",
                "info": "Follow the activation link. In local development, look in the server terminal.",
            },
        )
    return render(request, "auth.html", {"title": "Join TimeBank", "form": form})


def activate(request, pk, token):
    u = get_object_or_404(User, pk=pk, is_active=False)
    if not default_token_generator.check_token(u, token):
        return render(
            request, "auth.html", {"title": "Invalid or expired link"}, status=400
        )
    u.is_active = True
    u.save()
    return redirect("/login/")


class Profile(s.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ("college", "bio")


class Skill(s.ModelSerializer):
    class Meta:
        model = Offer
        fields = ("id", "skill", "category", "level", "description")


class Availability(s.Serializer):
    offer = s.IntegerField(min_value=1)
    start = s.DateTimeField()
    minutes = s.ChoiceField(choices=[15, 30, 45, 60])


class RequestSlot(s.Serializer):
    slot = s.IntegerField(min_value=1)


class Feedback(s.Serializer):
    booking = s.IntegerField(min_value=1)
    rating = s.IntegerField(min_value=1, max_value=5)
    comment = s.CharField(max_length=300, allow_blank=True, required=False)


class Action(s.Serializer):
    action = s.ChoiceField(choices=["accept", "reject", "cancel", "confirm"])
    note = s.CharField(max_length=200, allow_blank=True, required=False)


def validated(cls, request):
    obj = cls(data=request.data)
    obj.is_valid(raise_exception=True)
    return obj.validated_data


@api_view(["GET", "PATCH"])
def profile(request):
    w = request.user.wallet
    if request.method == "PATCH":
        form = Profile(w, data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        with transaction.atomic():
            Wallet.objects.filter(pk=w.pk).update(**form.validated_data)
            w.refresh_from_db()
    return Response(
        dict(
            Profile(w).data,
            username=request.user.username,
            available=w.available,
            reserved=w.reserved,
            history=request.user.entry_set.order_by("-pk").values(
                "created", "kind", "change", "booking_id"
            ),
        )
    )


@api_view(["GET", "POST"])
def offers(request):
    if request.method == "POST":
        obj = Offer.objects.create(mentor=request.user, **validated(Skill, request))
        return Response(Skill(obj).data, 201)
    taken = Booking.objects.filter(
        status__in=["pending", "accepted", "completed"]
    ).values("slot_id")
    slots = (
        Slot.objects.filter(active=True, start__gt=now())
        .exclude(pk__in=taken)
        .order_by("start")
    )
    items = (
        Offer.objects.filter(active=True, mentor__is_active=True)
        .select_related("mentor__wallet")
        .prefetch_related(Prefetch("slots", queryset=slots, to_attr="free"))
        .order_by("-pk")
    )
    reviews = {}
    for r in Review.objects.values(
        "booking__slot__offer__mentor_id", "rating", "comment"
    ):
        reviews.setdefault(r.pop("booking__slot__offer__mentor_id"), []).append(r)
    result = []
    for o in items:
        rs = reviews.get(o.mentor_id, [])
        result.append(
            dict(
                Skill(o).data,
                mentor=o.mentor.username,
                bio=o.mentor.wallet.bio,
                college=o.mentor.wallet.college,
                reviews=rs,
                rating=round(sum(x["rating"] for x in rs) / len(rs), 1) if rs else 0,
                slots=[dict(id=t.pk, start=t.start, minutes=t.minutes) for t in o.free],
            )
        )
    return Response(result)


@api_view(["PATCH", "DELETE"])
@transaction.atomic
def edit(request, pk):
    ops.lock(request.user.pk)
    o = get_object_or_404(Offer, pk=pk, mentor=request.user, active=True)
    ops.require(
        not Booking.objects.filter(
            slot__offer=o, status__in=["pending", "accepted"]
        ).exists(),
        "Finish open bookings first.",
    )
    if request.method == "DELETE":
        o.active = False
        o.save()
        o.slots.update(active=False)
        return Response(status=204)
    form = Skill(o, data=request.data, partial=True)
    form.is_valid(raise_exception=True)
    if o.slots.filter(booking__isnull=False).exists():
        ops.require(
            form.validated_data.get("skill", o.skill) == o.skill,
            "Create a new offer to change a booked skill.",
        )
    form.save()
    return Response(form.data)


@api_view(["POST"])
def slots(request):
    return Response(
        {"id": ops.publish(request.user, **validated(Availability, request)).pk}, 201
    )


@api_view(["DELETE"])
@transaction.atomic
def remove(request, pk):
    ops.lock(request.user.pk)
    t = get_object_or_404(Slot, pk=pk, offer__mentor=request.user)
    ops.require(
        not t.booking_set.filter(status__in=["pending", "accepted"]).exists(),
        "Cancel the booking first.",
    )
    t.active = False
    t.save()
    return Response(status=204)


@api_view(["GET", "POST"])
def sessions(request):
    u = request.user
    if request.method == "POST":
        return Response(
            {"id": ops.reserve(u, **validated(RequestSlot, request)).pk}, 201
        )
    rows = (
        Booking.objects.filter(Q(learner=u) | Q(slot__offer__mentor=u))
        .select_related("learner", "slot__offer__mentor", "review")
        .order_by("-pk")
    )
    return Response(
        [
            dict(
                id=b.pk,
                skill=b.slot.offer.skill,
                mentor=b.slot.offer.mentor.username,
                learner=b.learner.username,
                start=b.slot.start,
                end=b.slot.end,
                minutes=b.slot.minutes,
                status=b.status,
                note=b.note,
                confirmed=b.mentor_ok if b.slot.offer.mentor == u else b.learner_ok,
                reviewed=hasattr(b, "review"),
            )
            for b in rows
        ]
    )


@api_view(["POST"])
def action(request, pk):
    return Response(
        {
            "status": ops.transition(
                request.user, pk, **validated(Action, request)
            ).status
        }
    )


@api_view(["POST"])
def feedback(request):
    return Response(
        {"id": ops.review(request.user, **validated(Feedback, request)).pk}, 201
    )
