from django.contrib import admin
from .models import Booking, Entry, Wallet, Slot, Offer, Review


class Audit(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (Booking, Entry, Wallet, Slot, Offer, Review):
    admin.site.register(
        model,
        type(
            model.__name__ + "Admin",
            (Audit,),
            {"list_display": tuple(f.name for f in model._meta.fields)},
        ),
    )
