# Подключение страницы /booking/

1. Скопируйте папку `booking/` в корень проекта (рядом с `manage.py`). Если такая уже есть, сначала сравните.
2. В `settings.py` добавьте `"booking"` в `INSTALLED_APPS` (без этого Django не найдёт шаблон и статику).
3. В главном `urls.py`: `path("booking/", include("booking.urls")),` и импорт `include`.
4. Запуск: `python manage.py runserver`, затем http://127.0.0.1:8000/booking/

Существующие файлы, кроме этих двух строк, не меняются.
Замена фона: положите файл в `booking/static/booking/img/` и поменяйте путь `--bk-bg` в шаблоне.
