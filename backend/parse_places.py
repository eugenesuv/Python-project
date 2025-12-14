"""
Удобный скрипт для запуска парсинга с указанием количества мест
Использование: python parse_places.py [количество_мест]
"""
import asyncio
import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import AsyncSessionLocal
from app.services.parsing_service import ParsingService
from sqlalchemy import text


async def get_places_count(db):
    """Получить количество мест"""
    result = await db.execute(text("SELECT COUNT(*) FROM places WHERE is_active = true"))
    return result.scalar() or 0


async def parse_places(target_count: int = 20):
    """
    Запуск парсинга для добавления указанного количества мест
    
    Args:
        target_count: Желаемое количество новых мест для добавления
    """
    print("\n" + "="*70)
    print(f"ПАРСИНГ МЕСТ - ЦЕЛЬ: {target_count} НОВЫХ МЕСТ")
    print("="*70)
    
    # 20 крупнейших городов России по численности
    cities = [
        ("msk", "Москва"),
        ("spb", "Санкт-Петербург"),
        ("nsk", "Новосибирск"),
        ("ekb", "Екатеринбург"),
        ("kzn", "Казань"),
        ("nnv", "Нижний Новгород"),
        ("che", "Челябинск"),
        ("sam", "Самара"),
        ("omsk", "Омск"),
        ("rnd", "Ростов-на-Дону"),
        ("ufa", "Уфа"),
        ("krasnoyarsk", "Красноярск"),
        ("voronezh", "Воронеж"),
        ("perm", "Пермь"),
        ("volgograd", "Волгоград"),
        ("krasnodar", "Краснодар"),
        ("saratov", "Саратов"),
        ("tyumen", "Тюмень"),
        ("tolyatti", "Тольятти"),
        ("izhevsk", "Ижевск"),
    ]
    
    async with AsyncSessionLocal() as db:
        initial_count = await get_places_count(db)
        print(f"\n📊 Текущее количество мест в БД: {initial_count}")
        print(f"🌍 Будем парсить {len(cities)} городов России")
        
        service = ParsingService(db)
        
        # Рассчитываем лимит на город: делим целевое количество на количество городов
        limit_per_city = max(target_count // len(cities) + 10, 20)  # Минимум 20 на город
        
        # Используем несколько источников для получения большего количества мест
        # Исключаем yandex_maps, так как Playwright не работает в Docker
        sources = ["kudago"]  # Пока только KudaGo работает надежно
        # Используем разные категории для KudaGo
        queries = ["restaurants", "theater", "cinema", "museum", "exhibition", "concert-hall", "attractions"]
        
        print(f"\n🚀 Параметры парсинга:")
        print(f"   Источники: {sources}")
        print(f"   Запросы: {queries}")
        print(f"   Лимит на город: {limit_per_city}")
        print(f"   Ожидаем добавить ~{target_count} новых мест\n")
        
        total_saved = 0
        city_results = {}
        
        try:
            for city_code, city_name in cities:
                print(f"\n{'='*70}")
                print(f"🏙️  ПАРСИНГ ГОРОДА: {city_name} ({city_code})")
                print(f"{'='*70}\n")
                
                # Парсим для каждого города
                city_count_before = await get_places_count(db)
                
                results = await service.parse_and_save(
                    sources=sources,
                    queries=queries,
                    limit_per_query=limit_per_city,
                    city=city_code  # Передаем код города
                )
                
                city_count_after = await get_places_count(db)
                city_saved = city_count_after - city_count_before
                total_saved += city_saved
                city_results[city_name] = city_saved
                
                print(f"\n✅ {city_name}: добавлено {city_saved} новых мест")
                
                # Если уже достигли цели, можно остановиться
                if total_saved >= target_count:
                    print(f"\n🎯 Цель достигнута! Добавлено {total_saved} мест (цель: {target_count})")
                    break
            
            final_count = await get_places_count(db)
            added_count = final_count - initial_count
            
            print(f"\n" + "="*70)
            print("📊 РЕЗУЛЬТАТЫ ПАРСИНГА ПО ГОРОДАМ")
            print("="*70)
            for city_name, count in city_results.items():
                print(f"   {city_name}: {count} мест")
            print(f"\n📈 ОБЩАЯ СТАТИСТИКА БД:")
            print(f"   Было мест: {initial_count}")
            print(f"   Стало мест: {final_count}")
            print(f"   Добавлено новых: {added_count}")
            print(f"   Всего по городам: {total_saved} мест")
            
            if added_count >= target_count:
                print(f"\n✅ ЦЕЛЬ ДОСТИГНУТА! Добавлено {added_count} новых мест (цель: {target_count})")
            elif added_count > 0:
                print(f"\n⚠️  Добавлено {added_count} мест (меньше цели {target_count})")
                print(f"   Возможно, нужно увеличить лимит или использовать другие запросы")
            else:
                print(f"\n⚠️  Новых мест не добавлено (все были дубликатами)")
                print(f"   Рекомендуется увеличить лимит до {limit_per_query * 2} или использовать другие источники")
            
            print("="*70 + "\n")
            
            return added_count
            
        except Exception as e:
            print(f"\n❌ ОШИБКА: {e}")
            import traceback
            traceback.print_exc()
            return 0


def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(
        description='Запуск парсинга мест с указанием желаемого количества'
    )
    parser.add_argument(
        'count',
        type=int,
        nargs='?',
        default=20,
        help='Желаемое количество новых мест для добавления (по умолчанию: 20)'
    )
    
    args = parser.parse_args()
    
    if args.count < 1:
        print("❌ Количество мест должно быть больше 0")
        sys.exit(1)
    
    asyncio.run(parse_places(args.count))


if __name__ == "__main__":
    main()

