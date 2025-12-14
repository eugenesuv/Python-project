from tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.services.parsing_service import ParsingService
from asyncio import run as async_run
import redis
from app.core.config import settings


@celery_app.task(name="parse_telegram_channels")
def parse_telegram_channels():
    """Парсинг Telegram каналов"""
    async def _parse():
        async with AsyncSessionLocal() as db:
            service = ParsingService(db)
            # Получаем список каналов из конфига
            channels = settings.TELEGRAM_CHANNELS
            if not channels:
                print("⚠️  TELEGRAM_CHANNELS не настроены в конфиге")
                return 0
            
            print(f"📡 Начинаем парсинг {len(channels)} Telegram каналов...")
            total = 0
            for channel in channels:
                try:
                    print(f"🔍 Парсинг канала: {channel}")
                    places = await service.parse_telegram_channel(channel, limit=100)
                    saved = await service.save_parsed_places(places)
                    total += saved
                    print(f"✅ Канал {channel}: найдено {len(places)} мест, сохранено {saved}")
                except Exception as e:
                    print(f"❌ Ошибка при парсинге канала {channel}: {e}")
                    import traceback
                    traceback.print_exc()
                    continue
            return total
    
    try:
        result = async_run(_parse())
        print(f"✅ Парсинг Telegram завершен: сохранено {result} мест")
        return result
    except Exception as e:
        print(f"❌ Критическая ошибка парсинга Telegram: {e}")
        import traceback
        traceback.print_exc()
        raise


@celery_app.task(name="parse_web_sources")
def parse_web_sources():
    """Парсинг веб-источников"""
    async def _parse():
        async with AsyncSessionLocal() as db:
            service = ParsingService(db)
            
            # Источники и запросы для парсинга
            sources = ["yandex_maps", "kudago"]  # "afisha" можно добавить позже
            queries = ["рестораны", "бары", "клубы", "кафе", "пабы", "кофейни"]
            
            results = await service.parse_and_save(sources=sources, queries=queries)
            
            total = sum(results.values())
            print(f"✅ Парсинг веб-источников завершен:")
            for source, count in results.items():
                print(f"  - {source}: {count} мест")
            
            return total
    
    try:
        result = async_run(_parse())
        print(f"✅ Всего сохранено {result} мест из веб-источников")
        return result
    except Exception as e:
        print(f"❌ Ошибка парсинга веб-источников: {e}")
        import traceback
        traceback.print_exc()
        raise


@celery_app.task(name="update_place_embeddings")
def update_place_embeddings(place_id: int):
    """Обновление эмбеддингов для места"""
    from app.services.embedding_service import EmbeddingService
    
    async def _update():
        async with AsyncSessionLocal() as db:
            service = EmbeddingService(db)
            await service.generate_place_embedding(place_id)
    
    try:
        async_run(_update())
        print(f"✅ Обновлены эмбеддинги для места {place_id}")
    except Exception as e:
        print(f"❌ Ошибка обновления эмбеддингов для места {place_id}: {e}")
        raise


@celery_app.task(name="update_ratings")
def update_ratings():
    """Обновление рейтингов мест"""
    from sqlalchemy import text
    
    async def _update():
        async with AsyncSessionLocal() as db:
            # Пересчитываем средние рейтинги для всех мест
            # Это делается автоматически через SQL при запросах,
            # но можно добавить кэширование в отдельную таблицу
            result = await db.execute(text("""
                SELECT COUNT(*) FROM places WHERE is_active = true
            """))
            count = result.scalar()
            print(f"✅ Проверено {count} активных мест")
            return count
    
    try:
        result = async_run(_update())
        return result
    except Exception as e:
        print(f"❌ Ошибка обновления рейтингов: {e}")
        raise


@celery_app.task(name="invalidate_cache")
def invalidate_cache(pattern: str):
    """Инвалидация кэша по паттерну"""
    try:
        redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        keys = redis_client.keys(pattern)
        if keys:
            deleted = redis_client.delete(*keys)
            print(f"✅ Удалено {deleted} ключей из кэша по паттерну '{pattern}'")
            return deleted
        return 0
    except Exception as e:
        print(f"❌ Ошибка инвалидации кэша: {e}")
        raise
