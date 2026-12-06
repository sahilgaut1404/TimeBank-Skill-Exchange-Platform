from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.urls import path, include
from django.views.generic import TemplateView
from bank import views as v

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", login_required(TemplateView.as_view(template_name="index.html"))),
    path("signup/", v.signup),
    path("activate/<int:pk>/<str:token>/", v.activate),
    path("", include("django.contrib.auth.urls")),
    path("api/profile/", v.profile),
    path("api/offers/", v.offers),
    path("api/offers/<int:pk>/", v.edit),
    path("api/slots/", v.slots),
    path("api/slots/<int:pk>/", v.remove),
    path("api/sessions/", v.sessions),
    path("api/sessions/<int:pk>/", v.action),
    path("api/reviews/", v.feedback),
]
