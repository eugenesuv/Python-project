"""
Скрипт для добавления тестовых данных в базу данных
Запуск: docker-compose exec backend python scripts/add_test_data.py
"""
import asyncio
import json
import sys
import os

# Добавляем корневую директорию в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def add_test_places():
    """Добавление тестовых мест"""
    async with AsyncSessionLocal() as db:
        # Проверяем есть ли уже места
        result = await db.execute(text("SELECT COUNT(*) FROM places"))
        count = result.scalar()
        
        if count > 0:
            print(f"В базе уже есть {count} мест. Пропускаем добавление.")
            return
        
        # Тестовые места
        test_places = [
            {
                "name": "Джаз-клуб JFC",
                "city": "Санкт-Петербург",
                "address": "Шпалерная ул., 33",
                "geo_point": {"lat": 59.9486, "lng": 30.3603},
                "categories": ["бар", "клуб"],
                "tags": ["джаз", "живая музыка", "вечер"],
                "price_range": "medium",
                "hours_json": {
                    "monday": "19:00-02:00",
                    "tuesday": "19:00-02:00",
                    "wednesday": "19:00-02:00",
                    "thursday": "19:00-02:00",
                    "friday": "19:00-03:00",
                    "saturday": "19:00-03:00",
                    "sunday": "19:00-02:00"
                },
                "description": "Легендарный джаз-клуб в центре Петербурга. Живая музыка каждый вечер, отличная атмосфера и качественные напитки.",
                "source": "manual"
            },
            {
                "name": "Ресторан Палкин",
                "city": "Санкт-Петербург",
                "address": "Невский пр., 47",
                "geo_point": {"lat": 59.9343, "lng": 30.3351},
                "categories": ["ресторан"],
                "tags": ["русская кухня", "премиум", "исторический"],
                "price_range": "expensive",
                "hours_json": {
                    "monday": "12:00-23:00",
                    "tuesday": "12:00-23:00",
                    "wednesday": "12:00-23:00",
                    "thursday": "12:00-23:00",
                    "friday": "12:00-00:00",
                    "saturday": "12:00-00:00",
                    "sunday": "12:00-23:00"
                },
                "description": "Исторический ресторан русской кухни на Невском проспекте. Отличное место для ужина в центре города.",
                "source": "manual"
            },
            {
                "name": "Бар Баррикада",
                "city": "Санкт-Петербург",
                "address": "пр. Обуховской Обороны, 76",
                "geo_point": {"lat": 59.9014, "lng": 30.4244},
                "categories": ["бар"],
                "tags": ["крафтовое пиво", "недорого", "атмосферно"],
                "price_range": "budget",
                "hours_json": {
                    "monday": "16:00-02:00",
                    "tuesday": "16:00-02:00",
                    "wednesday": "16:00-02:00",
                    "thursday": "16:00-02:00",
                    "friday": "16:00-03:00",
                    "saturday": "14:00-03:00",
                    "sunday": "14:00-02:00"
                },
                "description": "Уютный бар с большим выбором крафтового пива. Недорого и атмосферно.",
                "source": "manual"
            },
            {
                "name": "Кафе Счастье",
                "city": "Санкт-Петербург",
                "address": "ул. Петроградская, 2",
                "geo_point": {"lat": 59.9556, "lng": 30.3158},
                "categories": ["кафе", "ресторан"],
                "tags": ["завтраки", "кофе", "уютно"],
                "price_range": "medium",
                "hours_json": {
                    "monday": "09:00-22:00",
                    "tuesday": "09:00-22:00",
                    "wednesday": "09:00-22:00",
                    "thursday": "09:00-22:00",
                    "friday": "09:00-23:00",
                    "saturday": "10:00-23:00",
                    "sunday": "10:00-22:00"
                },
                "description": "Уютное кафе на Петроградской стороне. Отличные завтраки и кофе.",
                "source": "manual"
            },
            {
                "name": "Клуб А2",
                "city": "Санкт-Петербург",
                "address": "пр. Медиков, 3",
                "geo_point": {"lat": 59.9706, "lng": 30.3206},
                "categories": ["клуб"],
                "tags": ["концерты", "электронная музыка", "танцы"],
                "price_range": "medium",
                "hours_json": {
                    "friday": "22:00-06:00",
                    "saturday": "22:00-06:00"
                },
                "description": "Популярный клуб для концертов и вечеринок. Электронная музыка и живая атмосфера.",
                "source": "manual"
            }
        ]
        
        # Добавляем места
        for place_data in test_places:
            await db.execute(
                text("""
                INSERT INTO places (name, city, address, geo_point, categories, tags, price_range, hours_json, description, source, is_active)
                VALUES (:name, :city, :address, :geo_point, :categories, :tags, :price_range, :hours_json, :description, :source, true)
                """),
                {
                    "name": place_data["name"],
                    "city": place_data["city"],
                    "address": place_data["address"],
                    "geo_point": json.dumps(place_data["geo_point"]),
                    "categories": place_data["categories"],
                    "tags": place_data["tags"],
                    "price_range": place_data["price_range"],
                    "hours_json": json.dumps(place_data["hours_json"]),
                    "description": place_data["description"],
                    "source": place_data["source"]
                }
            )
        
        await db.commit()
        print(f"✅ Добавлено {len(test_places)} тестовых мест!")


async def main():
    """Главная функция"""
    try:
        await add_test_places()
        print("\n✅ Тестовые данные успешно добавлены!")
        print("\nТеперь вы можете:")
        print("1. Открыть http://localhost:3000/places - увидеть список мест")
        print("2. Использовать чат для поиска мест")
        print("3. Зарегистрироваться и оставить отзывы")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

