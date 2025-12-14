from tasks.celery_app import celery_app
from tasks.parsing_tasks import parse_telegram_channels, parse_web_sources, update_ratings

celery_app.conf.beat_schedule = {
    "parse-telegram-channels": {
        "task": "parse_telegram_channels",
        "schedule": 3600.0,  # Каждый час
    },
    "parse-web-sources": {
        "task": "parse_web_sources",
        "schedule": 7200.0,  # Каждые 2 часа
    },
    "update-ratings": {
        "task": "update_ratings",
        "schedule": 1800.0,  # Каждые 30 минут
    },
}

