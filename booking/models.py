
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .config import BOOKING


class Extra(models.Model):
    """
    Дополнительные услуги, которые клиент может выбрать при бронировании.

    Поддерживаемые типы:
        broom — веник;
        tea — чай.

    Услуги можно временно отключать через is_active,
    не удаляя их из базы данных.
    """

    KINDS = [
        ("broom", "Веник"),
        ("tea", "Чай"),
    ]

    kind = models.CharField(
        "Тип",
        max_length=10,
        choices=KINDS,
    )
    name = models.CharField(
        "Название",
        max_length=100,
    )
    price = models.PositiveIntegerField(
        "Цена, ₽",
    )
    is_active = models.BooleanField(
        "Доступно",
        default=True,
    )

    class Meta:
        """Настройки отображения дополнительных услуг в Django Admin."""

        ordering = ["kind", "id"]
        verbose_name, verbose_name_plural = "услуга", "Услуги"

    def __str__(self):
        """
        Возвращает название услуги и её стоимость.

        Используется для отображения объекта в админке
        и других представлениях Django.
        """
        return f"{self.name}, {self.price} ₽"


class Holiday(models.Model):
    """
    Дополнительные праздничные даты.

    Используются при расчёте стоимости бронирования.
    Для таких дат применяется тариф выходного или праздничного дня.

    Позволяет добавлять праздники непосредственно через админку,
    не изменяя основной конфигурационный файл.
    """

    date = models.DateField(
        "Дата",
        unique=True,
    )
    name = models.CharField(
        "Название",
        max_length=100,
        blank=True,
    )

    class Meta:
        """Настройки отображения праздничных дат в Django Admin."""

        verbose_name, verbose_name_plural = (
            "праздничный день",
            "Праздничные дни",
        )

    def __str__(self):
        """
        Возвращает дату праздника и его название.
        """
        return f"{self.date:%d.%m.%Y} {self.name}"


class ClosedDate(models.Model):
    """
    Даты, когда баня недоступна для бронирования.

    Используется для временного закрытия отдельных дней,
    например из-за технического обслуживания или ремонта.

    Закрытые даты учитываются при проверке доступности
    календаря бронирования.
    """

    date = models.DateField(
        "Дата",
        unique=True,
    )
    reason = models.CharField(
        "Причина",
        max_length=200,
        blank=True,
    )

    class Meta:
        """Настройки отображения закрытых дат в Django Admin."""

        verbose_name, verbose_name_plural = (
            "закрытая дата",
            "Закрытые даты",
        )

    def __str__(self):
        """
        Возвращает дату закрытия и причину недоступности.
        """
        return f"{self.date:%d.%m.%Y} {self.reason}"


class BookingLock(models.Model):
    """
    Техническая модель для предотвращения одновременного бронирования.

    Используется как общая блокировка при создании заявок.
    Помогает избежать ситуации, когда два клиента одновременно
    пытаются занять один и тот же временной интервал.

    Предполагается использование одной служебной записи.
    """

    counter = models.PositiveBigIntegerField(
        default=0,
    )


class Booking(models.Model):
    """
    Основная модель бронирования бани.

    Хранит информацию о заявке:
        - дату и время посещения;
        - продолжительность бронирования;
        - количество гостей;
        - контактные данные клиента;
        - выбранные дополнительные услуги;
        - предварительную стоимость;
        - текущий статус заявки.

    При проверке модели метод clean() контролирует,
    чтобы бронирование не пересекалось с другими заявками
    и обязательными перерывами на подготовку бани.
    """

    # Возможные статусы бронирования.
    NEW = "new"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

    STATUSES = [
        (NEW, "Новая"),
        (CONFIRMED, "Подтверждена"),
        (CANCELLED, "Отменена"),
    ]

    # Дата посещения.
    date = models.DateField(
        "Дата",
        db_index=True,
    )

    # Час начала посещения в диапазоне от 0 до 23.
    start_hour = models.PositiveSmallIntegerField(
        "Час начала",
        validators=[MaxValueValidator(23)],
    )

    # Продолжительность посещения.
    # Минимальное и максимальное значения задаются конфигурацией.
    duration = models.PositiveSmallIntegerField(
        "Часов",
        validators=[
            MinValueValidator(BOOKING["minHours"]),
            MaxValueValidator(23),
        ],
    )

    # Количество гостей.
    guests = models.PositiveSmallIntegerField(
        "Гостей",
        validators=[
            MinValueValidator(1),
            MaxValueValidator(BOOKING["maxGuests"]),
        ],
    )

    # Контактные данные клиента.
    name = models.CharField(
        "Имя",
        max_length=100,
    )
    phone = models.CharField(
        "Телефон",
        max_length=30,
    )
    email = models.EmailField(
        "Email",
    )

    # Дополнительные услуги.
    # PROTECT запрещает удаление услуги, если она используется в заявке.
    broom = models.ForeignKey(
        Extra,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        limit_choices_to={"kind": "broom"},
        verbose_name="Веник",
    )
    tea = models.ForeignKey(
        Extra,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        limit_choices_to={"kind": "tea"},
        verbose_name="Чай",
    )

    # Дополнительная информация от клиента.
    comment = models.TextField(
        "Комментарий",
        max_length=1000,
        blank=True,
    )

    # Предварительная стоимость заявки.
    # Не редактируется вручную через стандартную форму модели.
    total = models.PositiveIntegerField(
        "Сумма, ₽",
        default=0,
        editable=False,
    )

    # Текущий статус заявки.
    status = models.CharField(
        "Статус",
        max_length=10,
        choices=STATUSES,
        default=NEW,
    )

    # Дата и время создания заявки.
    created_at = models.DateTimeField(
        "Создана",
        auto_now_add=True,
    )

    class Meta:
        """Настройки сортировки и отображения бронирований в Django Admin."""

        ordering = ["-date", "-start_hour"]
        verbose_name, verbose_name_plural = (
            "бронирование",
            "Бронирования",
        )

    def __str__(self):
        """
        Возвращает краткое представление бронирования.

        Используется в списках Django Admin и при ссылках
        на объект из других частей приложения.
        """
        return (
            f"№{self.pk} {self.date:%d.%m.%Y} "
            f"{self.start_hour:02}:00, {self.name}"
        )

    def clean(self):
        """
        Выполняет дополнительную проверку корректности бронирования.

        Проверяет:
            - наличие необходимых данных для проверки времени;
            - отсутствие конфликта с другими бронированиями;
            - соблюдение перерыва на подготовку бани.

        Отменённые заявки не участвуют в проверке конфликтов.

        При обнаружении конфликта выбрасывает ValidationError.
        """
        from .services import has_conflict

        if (
            self.status == self.CANCELLED
            or None in (self.date, self.start_hour, self.duration)
        ):
            return

        if has_conflict(self):
            raise ValidationError(
                "Это время пересекается с другой бронью "
                "или подготовкой бани."
            )
