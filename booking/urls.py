from django.urls import path

from . import views

app_name = "booking"
urlpatterns = [
    path("booking/", views.BookingView.as_view(), name="page"),
    path("api/booking/availability/", views.availability, name="availability"),
]
