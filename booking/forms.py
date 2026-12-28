import re
from datetime import datetime, timedelta

from django import forms
from django.db import transaction
from django.db.models import F

from .config import BOOKING
from .models import Booking, BookingLock, ClosedDate, Extra
from .services import bath_now, calculate_total, get_preparation_time


class BookingForm(forms.ModelForm):
    time = forms.IntegerField(min_value=0, max_value=23)
    broom = forms.ModelChoiceField(Extra.objects.filter(kind="broom", is_active=True), required=False)
    tea = forms.ModelChoiceField(Extra.objects.filter(kind="tea", is_active=True), required=False)

    class Meta:
        model = Booking
        fields = ["name", "phone", "email", "date", "duration", "guests", "broom", "tea", "comment"]

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if not 10 <= len(re.sub(r"\D", "", phone)) <= 15:
            raise forms.ValidationError("Проверьте номер телефона.")
        return phone

    def clean_duration(self):
        duration = self.cleaned_data["duration"]
        if duration > BOOKING["maxHours"]:
            raise forms.ValidationError(f"Не больше {BOOKING['maxHours']} часов.")
        return duration

    def _post_clean(self):
        # start_hour нужен до проверки пересечений в Booking.clean()
        self.instance.start_hour = self.cleaned_data.get("time")
        super()._post_clean()

    def clean(self):
        data = super().clean()
        date, time, duration = (data.get(k) for k in ("date", "time", "duration"))
        if date is None or time is None or duration is None:
            return data
        start = datetime.combine(date, datetime.min.time()) + timedelta(hours=time)
        if start < bath_now() + timedelta(hours=get_preparation_time(date)):
            raise forms.ValidationError(
                "До начала бронирования должно оставаться время на подготовку бани."
            )
        last = (start + timedelta(hours=duration, seconds=-1)).date()
        if ClosedDate.objects.filter(date__range=(date, last)).exists():
            raise forms.ValidationError("Эта дата недоступна.")
        # защита от засорения календаря заявками
        if Booking.objects.filter(phone=data.get("phone"), status=Booking.NEW,
                                  date__gte=bath_now().date()).count() >= 3:
            raise forms.ValidationError("Уже есть 3 неподтверждённые заявки. Дождитесь ответа.")
        return data


def create_booking(post):
    """Проверка и сохранение под общей блокировкой. Возвращает (бронь, форма)."""
    BookingLock.objects.get_or_create(pk=1)
    with transaction.atomic():
        BookingLock.objects.filter(pk=1).update(counter=F("counter") + 1)
        form = BookingForm(post)
        if not form.is_valid():
            return None, form
        booking = form.save(commit=False)
        booking.total = calculate_total(booking.date, booking.duration, [booking.broom, booking.tea])
        booking.save()
    return booking, form
