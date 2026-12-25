from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import Booking, ClosedDate, Extra
from .services import bath_now, calculate_total


class BookingTests(TestCase):
    def setUp(self):
        self.day = bath_now().date() + timedelta(days=30)

    def send(self, **changes):
        data = {"name": "Иван", "phone": "+79000000000", "email": "a@example.com",
                "date": self.day, "time": 12, "duration": 2, "guests": 2, **changes}
        return self.client.post(reverse("booking:page"), data)

    def test_prices(self):
        broom = Extra.objects.get(name="Дубовый веник")
        self.assertEqual(calculate_total(date(2027, 3, 3), 4, [broom]), 4950)  # среда
        self.assertEqual(calculate_total(date(2027, 3, 6), 3, []), 5400)  # суббота

    def test_create_and_emails(self):
        self.assertEqual(self.send().status_code, 201)
        self.assertEqual(Booking.objects.count(), 1)
        self.assertEqual(mail.outbox[0].to, ["a@example.com"])

    def test_buffer(self):
        self.send()
        self.assertEqual(self.send(time=15).status_code, 400)
        self.assertEqual(self.send(time=16).status_code, 201)

    def test_over_midnight(self):
        self.send(time=23)
        next_day = self.day + timedelta(days=1)
        self.assertEqual(self.send(date=next_day, time=2).status_code, 400)
        self.assertEqual(self.send(date=next_day, time=3).status_code, 201)

    def test_validation(self):
        for bad in ({"email": ""}, {"guests": 7}, {"duration": 1}, {"date": "2020-01-01"}, {"time": ""}):
            self.assertEqual(self.send(**bad).status_code, 400, bad)
        ClosedDate.objects.create(date=self.day)
        self.assertEqual(self.send().status_code, 400)

    def test_availability(self):
        self.send(time=23)
        data = self.client.get(reverse("booking:availability"), {"date": self.day}).json()
        self.assertEqual(data, {"available": True, "busy": [{"start": "23:00", "end": "01:00"}]})
        bad = self.client.get(reverse("booking:availability"), {"date": "2027-02-31"})
        self.assertEqual(bad.status_code, 400)

    def test_mail_failure_keeps_booking(self):
        with patch("booking.services.send_mail", side_effect=OSError), self.assertLogs("booking"):
            self.assertEqual(self.send().status_code, 201)
        self.assertEqual(Booking.objects.count(), 1)

    def test_admin_confirm(self):
        self.send()
        self.client.force_login(User.objects.create_superuser("admin", "x@example.com", "pass"))
        url = reverse("admin:booking_booking_changelist")
        self.client.post(url, {"action": "confirm", "_selected_action": [Booking.objects.get().pk]})
        self.assertEqual(Booking.objects.get().status, "confirmed")
        self.assertIn("подтверждена", mail.outbox[-1].body)
        self.assertEqual(self.client.get(reverse("admin:booking_booking_add")).status_code, 200)
