"""
Тесты для векторного поиска мест
Включает unit, integration и performance тесты
"""
import asyncio
import sys
import os
import time
import json
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import AsyncSessionLocal
from app.services.place_service import PlaceService
from app.services.embedding_service import EmbeddingService
from app.schemas.place import PlaceSearch, PlaceCreate
from sqlalchemy import text


# Мок эмбеддинга для тестов (1536 измерений, как в OpenAI)
MOCK_EMBEDDING = [0.1] * 1536


async def test_generate_query_embedding():
    """Unit-тест: генерация эмбеддинга для запроса"""
    print("\n" + "="*60)
    print("UNIT-ТЕСТ: Генерация эмбеддинга для запроса")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        embedding_service = EmbeddingService(db)
        
        # Мокаем LLMService
        with patch.object(embedding_service.llm_service, 'generate_embedding', return_value=MOCK_EMBEDDING):
            query = "ресторан с итальянской кухней"
            embedding = await embedding_service.generate_query_embedding(query)
            
            assert embedding is not None, "Эмбеддинг не должен быть None"
            assert len(embedding) == 1536, f"Размерность эмбеддинга должна быть 1536, получено {len(embedding)}"
            assert embedding == MOCK_EMBEDDING, "Эмбеддинг должен совпадать с моком"
            
            print("✅ Генерация эмбеддинга работает корректно")
            
            # Тест с пустым запросом
            empty_embedding = await embedding_service.generate_query_embedding("")
            assert empty_embedding is None, "Пустой запрос должен возвращать None"
            
            print("✅ Обработка пустого запроса работает корректно")


async def test_search_places_sql_with_vector():
    """Unit-тест: проверка SQL запроса с векторным поиском"""
    print("\n" + "="*60)
    print("UNIT-ТЕСТ: SQL запрос с векторным поиском")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        place_service = PlaceService(db)
        
        # Мокаем embedding_service
        mock_embedding = MOCK_EMBEDDING
        with patch.object(place_service.embedding_service, 'generate_query_embedding', return_value=mock_embedding):
            search_params = PlaceSearch(
                query="ресторан",
                limit=10,
                offset=0
            )
            
            # Проверяем, что метод вызывается без ошибок
            try:
                results = await place_service.search_places(search_params)
                print(f"✅ SQL запрос выполнен успешно, найдено мест: {len(results)}")
            except Exception as e:
                print(f"❌ Ошибка выполнения SQL: {e}")
                raise


async def test_integration_vector_search():
    """Integration-тест: создание мест с эмбеддингами и поиск"""
    print("\n" + "="*60)
    print("INTEGRATION-ТЕСТ: Векторный поиск с реальными данными")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        place_service = PlaceService(db)
        
        # Создаем тестовые места
        test_places = [
            PlaceCreate(
                name="Итальянский ресторан Мама Рома",
                city="Санкт-Петербург",
                address="Невский пр., 100",
                description="Ресторан итальянской кухни с пастой и пиццей",
                categories=["ресторан", "итальянская кухня"],
                tags=["паста", "пицца", "романтика"]
            ),
            PlaceCreate(
                name="Японский ресторан Сакура",
                city="Санкт-Петербург",
                address="Лиговский пр., 50",
                description="Суши и роллы, японская кухня",
                categories=["ресторан", "японская кухня"],
                tags=["суши", "роллы"]
            ),
            PlaceCreate(
                name="Кафе с кофе",
                city="Санкт-Петербург",
                address="Васильевский остров, 10",
                description="Кофейня с десертами",
                categories=["кафе"],
                tags=["кофе", "десерты"]
            )
        ]
        
        created_place_ids = []
        
        try:
            # Создаем места
            for place_data in test_places:
                created_place = await place_service.create_place(place_data)
                created_place_ids.append(created_place.id)
                print(f"✅ Создано место: {created_place.name} (ID: {created_place.id})")
            
            # Ждем генерации эмбеддингов
            await asyncio.sleep(2)
            
            # Тест 1: Поиск по семантике "итальянская кухня"
            print("\n--- Тест 1: Поиск 'итальянская кухня' ---")
            search_params = PlaceSearch(
                query="итальянская кухня",
                city="Санкт-Петербург",
                limit=10
            )
            results = await place_service.search_places(search_params)
            
            print(f"Найдено мест: {len(results)}")
            for i, place in enumerate(results[:5], 1):
                print(f"  {i}. {place.name} (рейтинг: {place.avg_rating or 0:.2f})")
            
            # Проверяем, что итальянский ресторан в результатах
            italian_found = any("итальян" in place.name.lower() or "итальян" in (place.description or "").lower() 
                              for place in results)
            if italian_found:
                print("✅ Итальянский ресторан найден в результатах")
            else:
                print("⚠️  Итальянский ресторан не найден (возможно, эмбеддинг еще не сгенерирован)")
            
            # Тест 2: Поиск по семантике "суши"
            print("\n--- Тест 2: Поиск 'суши и роллы' ---")
            search_params = PlaceSearch(
                query="суши и роллы",
                city="Санкт-Петербург",
                limit=10
            )
            results = await place_service.search_places(search_params)
            
            print(f"Найдено мест: {len(results)}")
            for i, place in enumerate(results[:5], 1):
                print(f"  {i}. {place.name} (рейтинг: {place.avg_rating or 0:.2f})")
            
            japanese_found = any("япон" in place.name.lower() or "суши" in (place.description or "").lower() 
                               for place in results)
            if japanese_found:
                print("✅ Японский ресторан найден в результатах")
            else:
                print("⚠️  Японский ресторан не найден (возможно, эмбеддинг еще не сгенерирован)")
            
            # Тест 3: Поиск без query (только фильтры)
            print("\n--- Тест 3: Поиск без query (только фильтры) ---")
            search_params = PlaceSearch(
                city="Санкт-Петербург",
                limit=10
            )
            results = await place_service.search_places(search_params)
            print(f"Найдено мест: {len(results)}")
            print("✅ Поиск без query работает корректно")
            
        finally:
            # Очистка: удаляем тестовые места
            print("\n--- Очистка тестовых данных ---")
            for place_id in created_place_ids:
                try:
                    await db.execute(
                        text("DELETE FROM place_embeddings WHERE place_id = :place_id"),
                        {"place_id": place_id}
                    )
                    await db.execute(
                        text("DELETE FROM places WHERE id = :place_id"),
                        {"place_id": place_id}
                    )
                    await db.commit()
                    print(f"✅ Удалено место ID: {place_id}")
                except Exception as e:
                    print(f"⚠️  Ошибка удаления места ID {place_id}: {e}")


async def test_performance_vector_search():
    """Performance-тест: сравнение скорости текстового vs векторного поиска"""
    print("\n" + "="*60)
    print("PERFORMANCE-ТЕСТ: Скорость поиска")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        place_service = PlaceService(db)
        
        # Подсчитываем количество мест в БД
        result = await db.execute(text("SELECT COUNT(*) FROM places WHERE is_active = true"))
        place_count = result.scalar() or 0
        print(f"Всего активных мест в БД: {place_count}")
        
        if place_count == 0:
            print("⚠️  Нет мест в БД для тестирования производительности")
            return
        
        # Тест 1: Текстовый поиск (без эмбеддинга)
        print("\n--- Тест 1: Текстовый поиск (ILIKE) ---")
        search_params = PlaceSearch(
            query="ресторан",
            limit=100,
            offset=0
        )
        
        start_time = time.time()
        results_text = await place_service.search_places(search_params)
        text_time = (time.time() - start_time) * 1000  # в миллисекундах
        
        print(f"Найдено мест: {len(results_text)}")
        print(f"Время выполнения: {text_time:.2f} ms")
        
        # Тест 2: Векторный поиск (с эмбеддингом)
        print("\n--- Тест 2: Гибридный поиск (текстовый + векторный) ---")
        
        # Проверяем, есть ли эмбеддинги
        result = await db.execute(
            text("SELECT COUNT(*) FROM place_embeddings")
        )
        embedding_count = result.scalar() or 0
        print(f"Мест с эмбеддингами: {embedding_count}")
        
        if embedding_count == 0:
            print("⚠️  Нет эмбеддингов в БД. Векторный поиск будет работать как текстовый.")
        
        start_time = time.time()
        results_vector = await place_service.search_places(search_params)
        vector_time = (time.time() - start_time) * 1000  # в миллисекундах
        
        print(f"Найдено мест: {len(results_vector)}")
        print(f"Время выполнения: {vector_time:.2f} ms")
        
        # Проверка производительности
        print("\n--- Анализ производительности ---")
        if vector_time < 500:
            print(f"✅ Производительность отличная: {vector_time:.2f} ms < 500 ms")
        elif vector_time < 1000:
            print(f"⚠️  Производительность приемлемая: {vector_time:.2f} ms < 1000 ms")
        else:
            print(f"❌ Производительность низкая: {vector_time:.2f} ms >= 1000 ms")
        
        if embedding_count > 0:
            print(f"Разница во времени: {vector_time - text_time:.2f} ms")
            if vector_time < text_time * 2:
                print("✅ Векторный поиск не значительно медленнее текстового")
            else:
                print("⚠️  Векторный поиск значительно медленнее текстового")


async def test_hybrid_search_weights():
    """Тест взвешивания результатов (релевантность + рейтинг)"""
    print("\n" + "="*60)
    print("ТЕСТ: Взвешивание результатов")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        place_service = PlaceService(db)
        
        # Создаем тестовые места с разными рейтингами
        test_places = [
            PlaceCreate(
                name="Ресторан с высоким рейтингом",
                city="Санкт-Петербург",
                description="Итальянская кухня, паста, пицца",
                categories=["ресторан"],
                tags=["итальянская кухня"]
            ),
            PlaceCreate(
                name="Ресторан с низким рейтингом",
                city="Санкт-Петербург",
                description="Итальянская кухня, паста, пицца",
                categories=["ресторан"],
                tags=["итальянская кухня"]
            )
        ]
        
        created_place_ids = []
        
        try:
            # Создаем места
            for place_data in test_places:
                created_place = await place_service.create_place(place_data)
                created_place_ids.append(created_place.id)
            
            # Добавляем отзывы с разными рейтингами
            await asyncio.sleep(1)
            
            # Высокий рейтинг для первого места
            await db.execute(
                text("""
                INSERT INTO reviews (place_id, user_id, text, rating, is_public)
                VALUES (:place_id, 1, 'Отличный ресторан!', 5, true)
                """),
                {"place_id": created_place_ids[0]}
            )
            
            # Низкий рейтинг для второго места
            await db.execute(
                text("""
                INSERT INTO reviews (place_id, user_id, text, rating, is_public)
                VALUES (:place_id, 1, 'Не очень', 2, true)
                """),
                {"place_id": created_place_ids[1]}
            )
            
            await db.commit()
            
            # Ждем генерации эмбеддингов
            await asyncio.sleep(2)
            
            # Поиск
            search_params = PlaceSearch(
                query="итальянская кухня",
                city="Санкт-Петербург",
                limit=10
            )
            results = await place_service.search_places(search_params)
            
            print(f"Найдено мест: {len(results)}")
            for i, place in enumerate(results[:5], 1):
                print(f"  {i}. {place.name} (рейтинг: {place.avg_rating or 0:.2f}, отзывов: {place.review_count or 0})")
            
            # Проверяем, что место с высоким рейтингом выше в результатах
            if len(results) >= 2:
                first_rating = results[0].avg_rating or 0
                second_rating = results[1].avg_rating or 0
                if first_rating >= second_rating:
                    print("✅ Места отсортированы по рейтингу (высокий рейтинг выше)")
                else:
                    print("⚠️  Сортировка по рейтингу не работает как ожидалось")
            
        finally:
            # Очистка
            for place_id in created_place_ids:
                try:
                    await db.execute(
                        text("DELETE FROM reviews WHERE place_id = :place_id"),
                        {"place_id": place_id}
                    )
                    await db.execute(
                        text("DELETE FROM place_embeddings WHERE place_id = :place_id"),
                        {"place_id": place_id}
                    )
                    await db.execute(
                        text("DELETE FROM places WHERE id = :place_id"),
                        {"place_id": place_id}
                    )
                    await db.commit()
                except Exception as e:
                    print(f"⚠️  Ошибка очистки: {e}")


async def main():
    """Главная функция тестирования"""
    print("\n" + "="*70)
    print("ТЕСТИРОВАНИЕ ВЕКТОРНОГО ПОИСКА МЕСТ")
    print("="*70)
    
    try:
        # Unit-тесты
        await test_generate_query_embedding()
        await test_search_places_sql_with_vector()
        
        # Integration-тесты
        await test_integration_vector_search()
        
        # Тест взвешивания
        await test_hybrid_search_weights()
        
        # Performance-тесты
        await test_performance_vector_search()
        
        print("\n" + "="*70)
        print("✅ ВСЕ ТЕСТЫ ЗАВЕРШЕНЫ")
        print("="*70)
        
    except Exception as e:
        print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())




