from django.urls import path

from starter.views import health

urlpatterns = [
    path("", health),
]
