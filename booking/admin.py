from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import Booking, ClosedDate, Extra, Holiday
from .services import calculate_total, email_client


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["id", "date", "time", "duration", "name", "phone", "guests", "total", "status"]
    list_filter = ["status", "date"]
    search_fields = ["name", "phone", "email"]
    date_hierarchy = "date"
    readonly_fields = ["total", "created_at"]
    actions = ["confirm", "cancel"]

    @admin.display(description="Начало", ordering="start_hour")
    def time(self, obj):
        return f"{obj.start_hour:02}:00"

    def save_model(self, request, obj, form, change):
        if not change or {"date", "duration", "broom", "tea"} & set(form.changed_data):
            obj.total = calculate_total(obj.date, obj.duration, [obj.broom, obj.tea])
        super().save_model(request, obj, form, change)
        if change and "status" in form.changed_data and not email_client(obj):
            self.message_user(request, "Письмо клиенту не отправлено.", messages.WARNING)

    def set_status(self, request, queryset, status):
        for booking in queryset.exclude(status=status):
            booking.status = status
            try:
                booking.full_clean()
            except ValidationError as error:
                self.message_user(request, f"{booking}: {' '.join(error.messages)}", messages.ERROR)
                continue
            booking.save(update_fields=["status"])
            if not email_client(booking):
                self.message_user(request, f"{booking}: письмо не отправлено.", messages.WARNING)

    @admin.action(description="Подтвердить и уведомить клиента")
    def confirm(self, request, queryset):
        self.set_status(request, queryset, Booking.CONFIRMED)

    @admin.action(description="Отменить и уведомить клиента")
    def cancel(self, request, queryset):
        self.set_status(request, queryset, Booking.CANCELLED)


@admin.register(Extra)
class ExtraAdmin(admin.ModelAdmin):
    list_display = ["name", "kind", "price", "is_active"]
    list_editable = ["price", "is_active"]


admin.site.register([Holiday, ClosedDate])
