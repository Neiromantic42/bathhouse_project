from datetime import date, datetime, timedelta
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

    def test_booking_page_loads(self):
        response = self.client.get(reverse("booking:page"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "booking/booking.html")

    def test_booking_page_contains_form_elements(self):
        response = self.client.get(reverse("booking:page"))

        self.assertEqual(response.status_code, 200)

        for element in (
                'id="bk-form"',
                'name="name"',
                'name="phone"',
                'name="email"',
                'name="date"',
                'name="time"',
                'name="duration"',
                'name="guests"',
                'name="broom"',
                'name="tea"',
                'name="comment"',
                'id="bk-cal"',
                'id="bk-days"',
                'id="bk-sum"',
                'id="bk-config"',
        ):
            self.assertContains(response, element)

    def test_booking_page_config(self):
        import json
        from django.utils.html import strip_tags

        response = self.client.get(reverse("booking:page"))
        self.assertEqual(response.status_code, 200)

        from html.parser import HTMLParser

        class ConfigParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.found = False
                self.content = ""

            def handle_starttag(self, tag, attrs):
                if tag == "script" and ("id", "bk-config") in attrs:
                    self.found = True

            def handle_data(self, data):
                if self.found:
                    self.content += data

            def handle_endtag(self, tag):
                if tag == "script" and self.found:
                    self.found = False

        parser = ConfigParser()
        parser.feed(response.content.decode())

        config = json.loads(parser.content)

        self.assertEqual(config["timeZone"], "Europe/Moscow")
        self.assertEqual(config["summerPreparation"], 2)
        self.assertEqual(config["winterPreparation"], 3)
        self.assertEqual(config["buffer"], 2)
        self.assertEqual(config["minHours"], 2)
        self.assertEqual(config["maxHours"], 8)
        self.assertEqual(config["maxGuests"], 6)
        self.assertIn("apiUrl", config)
        self.assertIn("brooms", config)
        self.assertIn("teas", config)

    @patch("booking.forms.bath_now")
    def test_summer_preparation(self, mock_now):
        mock_now.return_value = datetime(2027, 7, 10, 20, 0)

        self.day = date(2027, 7, 10)

        self.assertEqual(self.send(time=21).status_code, 400)
        self.assertEqual(self.send(time=22).status_code, 201)

    @patch("booking.forms.bath_now")
    def test_winter_preparation(self, mock_now):
        mock_now.return_value = datetime(2027, 1, 10, 20, 0)

        self.day = date(2027, 1, 10)

        self.assertEqual(self.send(time=22).status_code, 400)
        self.assertEqual(self.send(time=23).status_code, 201)
