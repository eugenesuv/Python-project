"""
Тестовый скрипт для проверки парсинга мест
Проверяет все источники и обработку ошибок
"""
import asyncio
import sys
from app.core.database import AsyncSessionLocal
from app.services.parsing_service import ParsingService


async def test_normalize_place_data():
    """Тест нормализации данных"""
    print("\n" + "="*60)
    print("ТЕСТ 1: Нормализация данных")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        service = ParsingService(db)
        
        # Тест 1: Валидные данные
        test_cases = [
            {
                "name": "Тестовый ресторан",
                "city": "Санкт-Петербург",
                "address": "Невский пр., 1",
                "categories": ["ресторан"],
                "description": "Хороший ресторан",
                "geo_point": '{"lat": 59.9343, "lng": 30.3351}',
                "hours_json": '{"monday": "10:00-22:00"}',
                "tags": ["уютно", "романтика"]
            },
            {
                "name": "Кафе без адреса",
                "city": "Санкт-Петербург",
                "categories": ["кафе"],
                "geo_point": {"lat": 59.9343, "lng": 30.3351},
                "tags": []
            },
            {
                "name": "Бар с невалидным JSON",
                "city": "Санкт-Петербург",
                "address": "Ул. Тестовая, 5",
                "categories": ["бар"],
                "geo_point": '{"lat": 59.9343, "lng": 30.3351',  # Невалидный JSON
                "hours_json": 'невалидный json'
            },
            {
                "name": "Клуб без категорий",
                "city": "Санкт-Петербург",
                "description": "Ночной клуб"
            },
            {
                "name": "",  # Пустое название - должно вернуть None
                "city": "Санкт-Петербург"
            }
        ]
        
        for i, test_data in enumerate(test_cases, 1):
            print(f"\nТест {i}: {test_data.get('name', 'Без названия')}")
            try:
                result = await service.normalize_place_data(test_data)
                if result:
                    print(f"  ✅ Успешно нормализовано")
                    print(f"     Название: {result.name}")
                    print(f"     Категории: {result.categories}")
                    print(f"     Geo_point: {result.geo_point}")
                    print(f"     Hours_json: {result.hours_json}")
                else:
                    print(f"  ⚠️  Вернуло None (ожидаемо для пустого названия)")
            except Exception as e:
                print(f"  ❌ Ошибка: {e}")
                import traceback
                traceback.print_exc()


async def test_kudago_parsing():
    """Тест парсинга KudaGo"""
    print("\n" + "="*60)
    print("ТЕСТ 2: Парсинг KudaGo")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        service = ParsingService(db)
        
        try:
            print("\nПарсинг KudaGo для запроса 'рестораны' (лимит: 5)...")
            places = await service.parse_kudago(query="рестораны", limit=5)
            print(f"✅ Найдено мест: {len(places)}")
            
            for i, place in enumerate(places[:3], 1):
                print(f"\n  Место {i}:")
                print(f"    Название: {place.get('name', 'N/A')}")
                print(f"    Адрес: {place.get('address', 'N/A')}")
                print(f"    Категории: {place.get('categories', [])}")
                print(f"    Geo_point: {place.get('geo_point', 'N/A')}")
                
        except Exception as e:
            print(f"❌ Ошибка при парсинге KudaGo: {e}")
            import traceback
            traceback.print_exc()


async def test_save_places():
    """Тест сохранения мест"""
    print("\n" + "="*60)
    print("ТЕСТ 3: Сохранение мест")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        service = ParsingService(db)
        
        # Тестовые данные с различными сценариями
        test_places = [
            {
                "name": "Тестовый ресторан 1",
                "city": "Санкт-Петербург",
                "address": "Тестовая ул., 1",
                "categories": ["ресторан"],
                "description": "Тестовое описание",
                "source": "test"
            },
            {
                "name": "Тестовое кафе",
                "city": "Санкт-Петербург",
                "categories": ["кафе"],
                "geo_point": {"lat": 59.9343, "lng": 30.3351},
                "source": "test"
            },
            {
                "name": "",  # Пустое название - должно быть пропущено
                "city": "Санкт-Петербург",
                "source": "test"
            },
            {
                "name": "Тестовый бар",
                "city": "Санкт-Петербург",
                "categories": ["бар"],
                "tags": ["уютно", "музыка"],
                "geo_point": '{"lat": 59.9343, "lng": 30.3351}',  # JSON строка
                "source": "test"
            }
        ]
        
        try:
            print(f"\nСохранение {len(test_places)} тестовых мест...")
            saved = await service.save_parsed_places(test_places)
            print(f"✅ Сохранено мест: {saved}")
            print(f"   (Ожидаемо: 3, так как одно место с пустым названием должно быть пропущено)")
        except Exception as e:
            print(f"❌ Ошибка при сохранении: {e}")
            import traceback
            traceback.print_exc()


async def test_full_parsing_flow():
    """Тест полного цикла парсинга"""
    print("\n" + "="*60)
    print("ТЕСТ 4: Полный цикл парсинга (KudaGo, лимит: 3)")
    print("="*60)
    
    async with AsyncSessionLocal() as db:
        service = ParsingService(db)
        
        try:
            # Тестируем только KudaGo, так как Яндекс.Карты требуют Playwright
            sources = ["kudago"]
            queries = ["рестораны"]
            
            print(f"\nЗапуск парсинга...")
            print(f"Источники: {sources}")
            print(f"Запросы: {queries}")
            print(f"Лимит: 3")
            
            results = await service.parse_and_save(
                sources=sources,
                queries=queries,
                limit_per_query=3
            )
            
            print(f"\n✅ Парсинг завершен!")
            for source, count in results.items():
                print(f"   {source}: {count} мест")
            print(f"   ВСЕГО: {sum(results.values())} мест")
            
        except Exception as e:
            print(f"❌ Ошибка при полном парсинге: {e}")
            import traceback
            traceback.print_exc()


async def main():
    """Главная функция тестирования"""
    print("\n" + "="*60)
    print("ТЕСТИРОВАНИЕ ПАРСИНГА МЕСТ")
    print("="*60)
    
    try:
        # Тест 1: Нормализация данных
        await test_normalize_place_data()
        
        # Тест 2: Парсинг KudaGo
        await test_kudago_parsing()
        
        # Тест 3: Сохранение мест
        await test_save_places()
        
        # Тест 4: Полный цикл
        await test_full_parsing_flow()
        
        print("\n" + "="*60)
        print("✅ ВСЕ ТЕСТЫ ЗАВЕРШЕНЫ")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())



