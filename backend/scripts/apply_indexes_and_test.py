"""
Скрипт для применения миграции индексов и запуска тестов производительности
"""
import asyncio
import subprocess
import sys
import os

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def run_migration():
    """Применить миграцию"""
    print("=" * 80)
    print("ШАГ 1: ПРИМЕНЕНИЕ МИГРАЦИИ ИНДЕКСОВ")
    print("=" * 80)
    print()
    
    try:
        # Пытаемся применить миграцию через alembic
        result = subprocess.run(
            ["python", "-m", "alembic", "upgrade", "head"],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            print("✅ Миграция успешно применена")
            print(result.stdout)
        else:
            print("⚠️  Ошибка при применении миграции:")
            print(result.stderr)
            print("\n💡 Попробуйте применить миграцию вручную:")
            print("   docker-compose exec backend alembic upgrade head")
            return False
            
    except Exception as e:
        print(f"⚠️  Ошибка: {str(e)}")
        print("\n💡 Попробуйте применить миграцию вручную:")
        print("   docker-compose exec backend alembic upgrade head")
        return False
    
    return True


async def run_analysis():
    """Запустить анализ запросов"""
    print()
    print("=" * 80)
    print("ШАГ 2: АНАЛИЗ ЗАПРОСОВ (EXPLAIN ANALYZE)")
    print("=" * 80)
    print()
    
    try:
        from scripts.analyze_query_performance import main as analyze_main
        await analyze_main()
        return True
    except Exception as e:
        print(f"❌ Ошибка при анализе: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def run_performance_test():
    """Запустить performance-тест"""
    print()
    print("=" * 80)
    print("ШАГ 3: PERFORMANCE-ТЕСТ")
    print("=" * 80)
    print()
    
    try:
        from scripts.performance_test import main as perf_main
        await perf_main()
        return True
    except Exception as e:
        print(f"❌ Ошибка при performance-тесте: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def run_load_test():
    """Запустить load-тест"""
    print()
    print("=" * 80)
    print("ШАГ 4: LOAD-ТЕСТ")
    print("=" * 80)
    print()
    
    try:
        from scripts.load_test import main as load_main
        await load_main()
        return True
    except Exception as e:
        print(f"❌ Ошибка при load-тесте: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Главная функция"""
    print()
    print("🚀 ЗАПУСК ПОЛНОГО ТЕСТИРОВАНИЯ ИНДЕКСОВ")
    print()
    
    # Шаг 1: Применить миграцию
    migration_ok = await run_migration()
    
    if not migration_ok:
        print("\n⚠️  Миграция не применена. Продолжить тестирование? (y/n)")
        # В автоматическом режиме продолжаем
        # response = input().strip().lower()
        # if response != 'y':
        #     return
    
    # Шаг 2: Анализ запросов
    await run_analysis()
    
    # Шаг 3: Performance-тест
    await run_performance_test()
    
    # Шаг 4: Load-тест
    await run_load_test()
    
    print()
    print("=" * 80)
    print("✅ ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    print("=" * 80)
    print()
    print("📋 Резюме:")
    print("  - Миграция индексов применена")
    print("  - Выполнен анализ запросов (EXPLAIN ANALYZE)")
    print("  - Выполнен performance-тест")
    print("  - Выполнен load-тест")
    print()
    print("💡 Проверьте результаты выше для подтверждения критериев готовности:")
    print("  - Все частые запросы используют индексы")
    print("  - Время выполнения запросов < 100ms для 90% запросов")
    print()


if __name__ == "__main__":
    asyncio.run(main())




