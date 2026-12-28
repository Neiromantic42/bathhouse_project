import json
import logging
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import send_mail

from .config import BOOKING
from .models import Booking, Holiday

log = logging.getLogger(__name__)


def bath_now():
    """
    Возвращает текущие дату и время по часовому поясу бани.

    Используется для проверки того, что клиент выбирает
    будущее время бронирования.
    Возвращает datetime без информации о часовом поясе.
    """
    return datetime.now(ZoneInfo(BOOKING["timeZone"])).replace(tzinfo=None)


def get_buffer(date):
    """
    Определяет продолжительность перерыва на подготовку бани.

    Летний сезон: с 15 апреля по 15 октября включительно — 1 час.
    Зимний сезон: с 16 октября по 14 апреля — 2 часа.

    Аргументы:
        date: дата бронирования (datetime.date).

    Возвращает:
        Количество часов на подготовку после посещения.
    """
    summer_start = (4, 15)
    summer_end = (10, 15)
    current = (date.month, date.day)

    if summer_start <= current <= summer_end:
        return 1

    return 2


def get_preparation_time(date):
    """Возвращает минимальное время подготовки перед бронированием."""
    current = (date.month, date.day)

    if (4, 15) <= current <= (10, 15):
        return BOOKING["summerPreparation"]

    return BOOKING["winterPreparation"]


def has_conflict(booking):
    """
    Проверяет, пересекается ли бронирование с другими заявками.

    Учитываются все заявки, кроме отменённых и самой проверяемой.
    Между посещениями обязательно выдерживается сезонный перерыв
    на уборку и подготовку бани.

    Продолжительность перерыва определяется датой предыдущего
    клиента, если проверяемая бронь идёт после него, либо датой
    проверяемой брони, если она идёт раньше.

    Аргументы:
        booking: объект Booking, который необходимо проверить.

    Возвращает:
        True — если найдено пересечение или нарушен перерыв.
        False — если время доступно.
    """
    day = timedelta(days=1)

    # Переводим даты и часы в единую шкалу часов.
    start = booking.date.toordinal() * 24 + booking.start_hour
    end = start + booking.duration

    # Проверяем бронирования за день до и после выбранной даты,
    # чтобы не пропустить пересечения через полночь.
    others = Booking.objects.filter(
        date__range=(booking.date - day, booking.date + day)
    )

    for other in others.exclude(
            status=Booking.CANCELLED
    ).exclude(pk=booking.pk):

        other_start = other.date.toordinal() * 24 + other.start_hour
        other_end = other_start + other.duration

        # Сначала проверяем непосредственное пересечение.
        if start < other_end and end > other_start:
            return True

        # Новая бронь начинается после предыдущего клиента.
        if start >= other_end:
            if start - other_end < get_buffer(other.date):
                return True

        # Новая бронь заканчивается до начала следующего клиента.
        else:
            if other_start - end < get_buffer(booking.date):
                return True

    return False


def calculate_total(date, duration, extras):
    """
    Рассчитывает предварительную стоимость бронирования.

    Учитывает:
        - будний или выходной день;
        - праздничные даты;
        - дополнительную стоимость веника и чая;
        - бесплатный третий час в будний день при бронировании
          продолжительностью от трёх часов.

    Аргументы:
        date: дата посещения.
        duration: продолжительность бронирования в часах.
        extras: список выбранных дополнительных услуг.

    Возвращает:
        Итоговую предварительную стоимость в рублях.
    """
    weekend = (
            date.weekday() >= 5
            or f"{date:%m-%d}" in BOOKING["holidays"]
            or Holiday.objects.filter(date=date).exists()
    )

    rate = BOOKING["weekendPrice" if weekend else "weekdayPrice"]
    free = 1 if not weekend and duration >= 3 else 0

    return (duration - free) * rate + sum(x.price for x in extras if x)


def describe(b):
    """
    Формирует текстовое описание заявки на бронирование.

    Включает номер заявки, время посещения, количество гостей,
    дополнительные услуги и предварительную стоимость.

    Аргументы:
        b: объект Booking.

    Возвращает:
        Готовый текст для email и Telegram-уведомлений.
    """
    start = datetime.combine(
        b.date, datetime.min.time()
    ) + timedelta(hours=b.start_hour)

    end = start + timedelta(hours=b.duration)

    extras = ", ".join(
        x.name for x in (b.broom, b.tea) if x
    ) or "нет"

    return (
        f"Заявка №{b.pk}\n"
        f"{start:%d.%m.%Y %H:%M} — {end:%d.%m.%Y %H:%M}\n"
        f"Гостей: {b.guests}\n"
        f"Дополнительно: {extras}\n"
        f"Предварительная сумма: {b.total} ₽"
    )


def email_client(b):
    """
    Отправляет клиенту письмо об изменении статуса бронирования.
    """

    heading = {
        Booking.NEW: "Мы получили вашу заявку. Она ожидает подтверждения администратором.",
        Booking.CONFIRMED: "Ваша бронь подтверждена.",
        Booking.CANCELLED: "Ваша бронь отменена.",
    }[b.status]

    message = f"{heading}\n\n{describe(b)}"

    if b.status == Booking.NEW:
        message += (
            "\n\nРеквизиты для предоплаты:\n"
            "Получатель: Александр Т.\n"
            "Банк: Т-Банк\n"
            "Перевод через СБП по номеру телефона:\n"
            "+7 (939) 316-96-66\n\n"
            "После оплаты дождитесь подтверждения бронирования "
            "администратором."
        )

    try:
        send_mail(
            "Бронирование бани",
            message,
            None,
            [b.email],
        )
        return True

    except Exception:
        log.exception("Письмо по заявке %s не отправлено", b.pk)
        return False


def notify_admin(b):
    """
    Отправляет администратору уведомление о новой заявке.

    Использует настройки проекта:
        BOOKING_ADMIN_EMAILS — список email-адресов;
        BOOKING_TELEGRAM_TOKEN — токен Telegram-бота;
        BOOKING_TELEGRAM_CHAT_ID — идентификатор чата.

    Email и Telegram отправляются независимо друг от друга.
    Отсутствие настроек или ошибка отправки не должны мешать
    сохранению заявки.

    Аргументы:
        b: объект Booking.

    Возвращает:
        Ничего. Результаты отправки фиксируются в логах.
    """
    text = (
        f"{describe(b)}\n"
        f"{b.name}, {b.phone}, {b.email}\n"
        f"{b.comment}"
    )

    recipients = getattr(settings, "BOOKING_ADMIN_EMAILS", [])
    token = getattr(settings, "BOOKING_TELEGRAM_TOKEN", "")
    chat = getattr(settings, "BOOKING_TELEGRAM_CHAT_ID", "")

    try:
        if recipients:
            send_mail(
                "Новая заявка на баню",
                f"{text}\n\n"
                f"Открыть заявку в админке:\n"
                f"https://banya-laishevo.ru/admin/booking/booking/{b.pk}/change/",
                None,
                recipients,
            )
    except Exception:
        log.exception(
            "Письмо администратору по заявке %s не отправлено",
            b.pk,
        )

    if token and chat:
        try:
            request = urllib.request.Request(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json.dumps({"chat_id": chat, "text": text}).encode(),
                {"Content-Type": "application/json"},
            )
            urllib.request.urlopen(request, timeout=5).close()

        except Exception:
            # Не выводим текст исключения: в нём может оказаться токен.
            log.error(
                "Telegram по заявке %s не отправлен",
                b.pk,
            )
