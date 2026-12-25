from django.http import JsonResponse
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from .config import BOOKING
from .forms import create_booking
from .models import Booking, ClosedDate, Extra, Holiday
from .services import email_client, notify_admin


class BookingView(TemplateView):
    template_name = "booking/booking.html"

    def get_context_data(self, **kwargs):
        def extras(kind):
            rows = Extra.objects.filter(kind=kind, is_active=True)
            return [{"id": str(x.pk), "name": x.name, "price": x.price} for x in rows]

        config = {
            **BOOKING,
            "demo": False,
            "apiUrl": reverse("booking:availability"),
            "holidays": BOOKING["holidays"] + [h.date.isoformat() for h in Holiday.objects.all()],
            "brooms": extras("broom"),
            "teas": extras("tea"),
        }
        return super().get_context_data(booking=config, **kwargs)

    def post(self, request):
        booking, form = create_booking(request.POST)
        if booking is None:
            errors = " ".join(e for items in form.errors.values() for e in items)
            return JsonResponse({"ok": False, "message": errors}, status=400)
        sent = email_client(booking)
        notify_admin(booking)
        message = f"Заявка №{booking.pk} принята и ждёт подтверждения. Сумма: {booking.total} ₽."
        message += (" Письмо отправлено на email." if sent
                    else " Письмо отправить не удалось, администратор свяжется с вами по телефону.")
        return JsonResponse({"ok": True, "message": message}, status=201)


@require_GET
def availability(request):
    try:
        date = parse_date(request.GET.get("date", ""))
    except ValueError:
        date = None
    if date is None:
        return JsonResponse({"error": "date: YYYY-MM-DD"}, status=400)
    busy = [
        {"start": f"{b.start_hour:02}:00", "end": f"{(b.start_hour + b.duration) % 24:02}:00"}
        for b in Booking.objects.filter(date=date).exclude(status=Booking.CANCELLED)
    ]
    response = JsonResponse(
        {"available": not ClosedDate.objects.filter(date=date).exists(), "busy": busy})
    response["Cache-Control"] = "no-store"
    return response
