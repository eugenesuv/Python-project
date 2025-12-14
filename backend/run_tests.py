"""
Скрипт для запуска тестов
"""
import subprocess
import sys
import os

def main():
    """Запуск тестов с покрытием"""
    # Устанавливаем кодировку UTF-8 для Windows
    if sys.platform == "win32":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    
    # Переходим в директорию скрипта
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    
    # Команда для запуска тестов
    cmd = [
        sys.executable, "-m", "pytest",
        "tests/",
        "-v",
        "--tb=short",
        "--cov=app",
        "--cov-report=term-missing",
        "--cov-report=html",
        "--cov-fail-under=70"
    ]
    
    try:
        print("Запуск тестов...")
        print(f"Команда: {' '.join(cmd)}")
        print("-" * 60)
        
        # Запускаем тесты с правильной кодировкой
        result = subprocess.run(
            cmd,
            cwd=script_dir,
            encoding='utf-8',
            errors='replace'
        )
        
        if result.returncode == 0:
            print("\nВсе тесты прошли успешно!")
            print("Отчет о покрытии сохранен в htmlcov/index.html")
        else:
            print("\nНекоторые тесты не прошли")
            sys.exit(1)
    except Exception as e:
        print(f"Ошибка при запуске тестов: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

