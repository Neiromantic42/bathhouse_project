# Используем Python 3.12 на минимальном образе Debian
FROM python:3.12-slim

# Не создаём .pyc-файлы и выводим логи сразу в терминал
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Рабочая директория приложения внутри контейнера
WORKDIR /app

# Сначала копируем зависимости — Docker сможет кэшировать их установку
COPY requirements.txt .

# Устанавливаем зависимости проекта
RUN pip install --no-cache-dir -r requirements.txt

# Копируем исходный код приложения
COPY . .

# Создаём обычного пользователя с UID 1000 вместо запуска от root
RUN useradd --uid 1000 --create-home app && chown -R app:app /app

# Все последующие команды выполняются от пользователя app
USER app

# Документируем порт приложения внутри контейнера
EXPOSE 8000

# Команда запуска Django через Gunicorn
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
