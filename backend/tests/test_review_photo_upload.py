"""
Тесты для загрузки фото в отзывах
"""
import pytest
import os
import tempfile
import shutil
from pathlib import Path
from io import BytesIO
from fastapi import status
from fastapi.testclient import TestClient
from PIL import Image

from app.core.file_validation import (
    validate_image_file,
    validate_file_size,
    validate_file_type,
    sanitize_filename,
    FileValidationError,
    MAX_IMAGE_SIZE,
    ALLOWED_IMAGE_TYPES
)


class TestFileValidation:
    """Unit-тесты для валидации файлов"""
    
    def test_validate_image_file_valid_jpeg(self):
        """Тест валидации валидного JPEG файла"""
        # Создаем валидный JPEG в памяти
        img = Image.new('RGB', (100, 100), color='red')
        img_bytes = BytesIO()
        img.save(img_bytes, format='JPEG')
        img_bytes.seek(0)
        file_content = img_bytes.read()
        
        is_valid, error = validate_image_file(file_content, "test.jpg")
        assert is_valid is True
        assert error is None
    
    def test_validate_image_file_valid_png(self):
        """Тест валидации валидного PNG файла"""
        # Создаем валидный PNG в памяти
        img = Image.new('RGB', (100, 100), color='blue')
        img_bytes = BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        file_content = img_bytes.read()
        
        is_valid, error = validate_image_file(file_content, "test.png")
        assert is_valid is True
        assert error is None
    
    def test_validate_image_file_too_large(self):
        """Тест валидации файла слишком большого размера"""
        # Создаем файл больше максимального размера
        large_content = b'\xff\xd8\xff' + b'x' * (MAX_IMAGE_SIZE + 1)
        
        is_valid, error = validate_image_file(large_content, "large.jpg")
        assert is_valid is False
        assert "превышает" in error.lower() or "size" in error.lower()
    
    def test_validate_image_file_invalid_type(self):
        """Тест валидации файла неверного типа"""
        # Создаем текстовый файл вместо изображения
        text_content = b"This is not an image file"
        
        is_valid, error = validate_image_file(text_content, "test.txt")
        assert is_valid is False
        assert error is not None
    
    def test_validate_image_file_empty(self):
        """Тест валидации пустого файла"""
        empty_content = b""
        
        is_valid, error = validate_image_file(empty_content, "empty.jpg")
        assert is_valid is False
        assert error is not None
    
    def test_sanitize_filename(self):
        """Тест санитизации имени файла"""
        # Тест с опасными символами
        dangerous = "../../etc/passwd.jpg"
        sanitized = sanitize_filename(dangerous)
        assert ".." not in sanitized
        assert "/" not in sanitized
        assert sanitized.endswith(".jpg")
        
        # Тест с нормальным именем
        normal = "my_photo.jpg"
        assert sanitize_filename(normal) == normal
        
        # Тест с очень длинным именем
        long_name = "a" * 200 + ".jpg"
        sanitized = sanitize_filename(long_name)
        assert len(sanitized) < len(long_name)
        assert sanitized.endswith(".jpg")


@pytest.mark.asyncio
class TestReviewPhotoUploadAPI:
    """Integration-тесты для API загрузки фото"""
    
    @pytest.fixture
    def temp_upload_dir(self):
        """Создаем временную директорию для загрузок"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        # Очищаем после теста
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
    
    def test_upload_photo_success(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест успешной загрузки фото"""
        # Мокаем UPLOAD_DIR
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Создаем валидное изображение
            img = Image.new('RGB', (100, 100), color='green')
            img_bytes = BytesIO()
            img.save(img_bytes, format='JPEG')
            img_bytes.seek(0)
            
            # Загружаем файл
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("test.jpg", img_bytes, "image/jpeg")},
                headers=auth_headers
            )
            
            assert response.status_code == status.HTTP_201_CREATED
            data = response.json()
            assert "url" in data
            assert data["url"].startswith("/uploads/")
            assert "filename" in data
            
            # Проверяем, что файл сохранен
            filename = data["url"].split("/")[-1]
            file_path = Path(temp_upload_dir) / filename
            assert file_path.exists()
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_photo_unauthorized(self, client: TestClient, temp_upload_dir, monkeypatch):
        """Тест загрузки фото без авторизации"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            img = Image.new('RGB', (100, 100), color='red')
            img_bytes = BytesIO()
            img.save(img_bytes, format='JPEG')
            img_bytes.seek(0)
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("test.jpg", img_bytes, "image/jpeg")}
            )
            
            assert response.status_code == status.HTTP_401_UNAUTHORIZED
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_photo_invalid_type(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест загрузки файла неверного типа"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Пытаемся загрузить текстовый файл
            text_file = BytesIO(b"This is not an image")
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("test.txt", text_file, "text/plain")},
                headers=auth_headers
            )
            
            assert response.status_code == status.HTTP_400_BAD_REQUEST
            data = response.json()
            assert "detail" in data
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_photo_too_large(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест загрузки файла слишком большого размера"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Создаем файл больше максимального размера
            large_content = b'\xff\xd8\xff' + b'x' * (MAX_IMAGE_SIZE + 1)
            large_file = BytesIO(large_content)
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("large.jpg", large_file, "image/jpeg")},
                headers=auth_headers
            )
            
            assert response.status_code == status.HTTP_400_BAD_REQUEST
            data = response.json()
            assert "detail" in data
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_photo_and_create_review(self, client: TestClient, auth_headers: dict, test_place, temp_upload_dir, monkeypatch):
        """Тест загрузки фото и создания отзыва с этим фото"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Загружаем фото
            img = Image.new('RGB', (100, 100), color='blue')
            img_bytes = BytesIO()
            img.save(img_bytes, format='JPEG')
            img_bytes.seek(0)
            
            upload_response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("test.jpg", img_bytes, "image/jpeg")},
                headers=auth_headers
            )
            
            assert upload_response.status_code == status.HTTP_201_CREATED
            upload_data = upload_response.json()
            photo_url = upload_data["url"]
            
            # Создаем отзыв с загруженным фото
            # Нужно получить полный URL
            full_url = f"http://test{photo_url}"
            
            review_response = client.post(
                "/api/v1/reviews/",
                json={
                    "place_id": test_place.id,
                    "rating": 5,
                    "text": "Great place with photo!",
                    "photos": [full_url]
                },
                headers=auth_headers
            )
            
            assert review_response.status_code == status.HTTP_201_CREATED
            review_data = review_response.json()
            assert len(review_data["photos"]) == 1
            assert review_data["photos"][0] == full_url
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)


@pytest.mark.asyncio
class TestReviewPhotoUploadSecurity:
    """Security-тесты для защиты от вредоносных файлов"""
    
    @pytest.fixture
    def temp_upload_dir(self):
        """Создаем временную директорию для загрузок"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
    
    def test_upload_script_file_disguised_as_image(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест защиты от загрузки скрипта под видом изображения"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Создаем файл с расширением .jpg, но содержащий невалидные данные
            # Используем безопасные тестовые данные вместо реального кода
            malicious_content = b'INVALID_SCRIPT_CONTENT_FOR_TESTING'
            # Добавляем JPEG заголовок, чтобы обмануть проверку расширения
            fake_jpeg = b'\xff\xd8\xff' + malicious_content
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("malicious.jpg", BytesIO(fake_jpeg), "image/jpeg")},
                headers=auth_headers
            )
            
            # Должна быть ошибка валидации, так как магические байты не соответствуют содержимому
            assert response.status_code == status.HTTP_400_BAD_REQUEST
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_path_traversal_attack(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест защиты от path traversal атаки"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Создаем валидное изображение
            img = Image.new('RGB', (100, 100), color='red')
            img_bytes = BytesIO()
            img.save(img_bytes, format='JPEG')
            img_bytes.seek(0)
            
            # Пытаемся использовать path traversal в имени файла
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("../../../etc/passwd.jpg", img_bytes, "image/jpeg")},
                headers=auth_headers
            )
            
            # Должна быть успешная загрузка, но имя файла должно быть санитизировано
            if response.status_code == status.HTTP_201_CREATED:
                data = response.json()
                filename = data["url"].split("/")[-1]
                # Проверяем, что путь не содержит опасных символов
                assert ".." not in filename
                assert "/" not in filename
                assert "\\" not in filename
                
                # Проверяем, что файл сохранен в правильной директории
                file_path = Path(temp_upload_dir) / filename
                assert file_path.exists()
                # Проверяем, что файл не вышел за пределы upload_dir
                assert str(file_path.resolve()).startswith(str(Path(temp_upload_dir).resolve()))
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_executable_file(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест защиты от загрузки исполняемого файла"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Создаем файл с расширением .exe
            # Используем безопасные тестовые данные вместо реального PE заголовка
            executable_content = b'TEST_EXECUTABLE_CONTENT_NOT_REAL_BINARY'
            executable_file = BytesIO(executable_content)
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("malicious.exe", executable_file, "application/x-msdownload")},
                headers=auth_headers
            )
            
            # Должна быть ошибка валидации
            assert response.status_code == status.HTTP_400_BAD_REQUEST
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_script_file_extension(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест защиты от загрузки файла с расширением скрипта"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # Создаем файл с расширением скрипта, но безопасным содержимым
            script_content = b'TEST_SCRIPT_CONTENT_FOR_VALIDATION'
            script_file = BytesIO(script_content)
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("test.script", script_file, "text/plain")},
                headers=auth_headers
            )
            
            # Должна быть ошибка валидации, так как это не изображение
            assert response.status_code == status.HTTP_400_BAD_REQUEST
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
    
    def test_upload_svg_with_script(self, client: TestClient, auth_headers: dict, temp_upload_dir, monkeypatch):
        """Тест защиты от загрузки SVG с встроенным скриптом"""
        from app.core.config import settings
        original_upload_dir = settings.UPLOAD_DIR
        monkeypatch.setattr(settings, "UPLOAD_DIR", temp_upload_dir)
        
        try:
            # SVG не входит в список разрешенных типов, но проверим
            # Используем безопасное содержимое для теста
            svg_content = b'<svg><text>TEST_CONTENT</text></svg>'
            svg_file = BytesIO(svg_content)
            
            response = client.post(
                "/api/v1/reviews/upload",
                files={"file": ("test.svg", svg_file, "image/svg+xml")},
                headers=auth_headers
            )
            
            # Должна быть ошибка валидации, так как SVG не разрешен
            assert response.status_code == status.HTTP_400_BAD_REQUEST
        finally:
            monkeypatch.setattr(settings, "UPLOAD_DIR", original_upload_dir)
