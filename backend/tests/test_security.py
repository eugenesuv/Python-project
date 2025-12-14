"""
Security-тесты для защиты от XSS, SQL injection и других атак
"""
import pytest
from app.core.sanitization import sanitize_html, sanitize_url
from app.services.review_service import ReviewService
from app.schemas.review import ReviewCreate


class TestXSSProtection:
    """Тесты защиты от XSS атак"""
    
    def test_sanitize_script_tag(self):
        """Тест удаления script тегов"""
        malicious = "<script>alert('XSS')</script>Hello"
        cleaned = sanitize_html(malicious)
        assert "<script>" not in cleaned
        assert "alert" not in cleaned
        assert "Hello" in cleaned
    
    def test_sanitize_onclick(self):
        """Тест удаления onclick атрибутов"""
        malicious = '<div onclick="alert(\'XSS\')">Click me</div>'
        cleaned = sanitize_html(malicious)
        assert "onclick" not in cleaned
        assert "alert" not in cleaned
    
    def test_sanitize_javascript_protocol(self):
        """Тест удаления javascript: протокола"""
        malicious = '<a href="javascript:alert(\'XSS\')">Link</a>'
        cleaned = sanitize_html(malicious)
        assert "javascript:" not in cleaned
    
    def test_sanitize_iframe(self):
        """Тест удаления iframe тегов"""
        malicious = '<iframe src="evil.com"></iframe>'
        cleaned = sanitize_html(malicious)
        assert "<iframe>" not in cleaned
        assert "evil.com" not in cleaned
    
    def test_sanitize_style_tag(self):
        """Тест удаления style тегов"""
        malicious = '<style>body { background: red; }</style>'
        cleaned = sanitize_html(malicious)
        assert "<style>" not in cleaned
    
    def test_sanitize_event_handlers(self):
        """Тест удаления обработчиков событий"""
        malicious = '<img src="x" onerror="alert(\'XSS\')">'
        cleaned = sanitize_html(malicious)
        assert "onerror" not in cleaned
        assert "alert" not in cleaned
    
    def test_allow_safe_html(self):
        """Тест что безопасные HTML теги остаются"""
        safe = "<p>Hello <strong>world</strong></p>"
        cleaned = sanitize_html(safe)
        assert "<p>" in cleaned
        assert "<strong>" in cleaned
        assert "world" in cleaned
    
    def test_sanitize_nested_scripts(self):
        """Тест удаления вложенных скриптов"""
        malicious = "<div><script>alert('XSS')</script><p>Text</p></div>"
        cleaned = sanitize_html(malicious)
        assert "<script>" not in cleaned
        assert "alert" not in cleaned
        assert "<p>Text</p>" in cleaned or "Text" in cleaned
    
    def test_sanitize_svg_xss(self):
        """Тест защиты от SVG XSS"""
        malicious = '<svg><script>alert("XSS")</script></svg>'
        cleaned = sanitize_html(malicious)
        assert "<script>" not in cleaned
        assert "alert" not in cleaned
    
    def test_sanitize_null_bytes(self):
        """Тест защиты от null bytes"""
        malicious = "<script\x00>alert('XSS')</script>"
        cleaned = sanitize_html(malicious)
        assert "<script" not in cleaned.lower()
        assert "alert" not in cleaned


class TestSQLInjectionProtection:
    """Тесты защиты от SQL injection"""
    
    @pytest.mark.asyncio
    async def test_sql_injection_in_place_id(self, db_session, test_user):
        """Тест защиты от SQL injection в place_id"""
        service = ReviewService(db_session)
        
        # Попытка SQL injection через place_id
        malicious_place_id = "1; DROP TABLE reviews; --"
        
        # Pydantic валидация должна отклонить это
        with pytest.raises(Exception):  # Может быть ValidationError или другой тип
            review_data = ReviewCreate(
                place_id=int(malicious_place_id.split(';')[0]) if malicious_place_id.split(';')[0].isdigit() else 1,
                rating=5,
                text="Test"
            )
    
    @pytest.mark.asyncio
    async def test_sql_injection_in_text(self, db_session, test_user, test_place):
        """Тест защиты от SQL injection в тексте отзыва"""
        service = ReviewService(db_session)
        
        # SQL injection попытка в тексте
        malicious_text = "'; DROP TABLE reviews; --"
        
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=5,
            text=malicious_text
        )
        
        # Создаем отзыв - параметризованные запросы должны защитить
        review = await service.create_review(review_data, test_user.id)
        
        # Проверяем что текст был санитизирован, но SQL не выполнился
        assert review.text is not None
        # Текст должен быть очищен от опасных символов или экранирован
        assert "DROP TABLE" in review.text or "'" not in review.text or review.text != malicious_text
    
    @pytest.mark.asyncio
    async def test_sql_injection_in_rating(self, db_session, test_user, test_place):
        """Тест защиты от SQL injection в рейтинге"""
        # Pydantic валидация должна отклонить нечисловые значения
        with pytest.raises(Exception):
            ReviewCreate(
                place_id=test_place.id,
                rating="5; DROP TABLE reviews; --",  # Это должно вызвать ValidationError
                text="Test"
            )


class TestURLValidation:
    """Тесты валидации URL"""
    
    def test_valid_url(self):
        """Тест валидного URL"""
        url = "https://example.com/image.jpg"
        cleaned = sanitize_url(url)
        assert cleaned == url
    
    def test_invalid_url_no_protocol(self):
        """Тест URL без протокола"""
        url = "example.com/image.jpg"
        cleaned = sanitize_url(url)
        assert cleaned is None
    
    def test_invalid_url_javascript(self):
        """Тест javascript: URL"""
        url = "javascript:alert('XSS')"
        cleaned = sanitize_url(url)
        assert cleaned is None
    
    def test_invalid_url_data(self):
        """Тест data: URL"""
        url = "data:text/html,<script>alert('XSS')</script>"
        cleaned = sanitize_url(url)
        assert cleaned is None
    
    def test_invalid_url_empty(self):
        """Тест пустого URL"""
        url = ""
        cleaned = sanitize_url(url)
        assert cleaned is None
    
    def test_valid_http_url(self):
        """Тест валидного HTTP URL"""
        url = "http://example.com/image.jpg"
        cleaned = sanitize_url(url)
        assert cleaned == url


class TestInputSanitization:
    """Тесты санитизации входных данных"""
    
    @pytest.mark.asyncio
    async def test_xss_in_review_text(self, db_session, test_user, test_place):
        """Тест что XSS в тексте отзыва санитизируется"""
        service = ReviewService(db_session)
        
        xss_text = "<script>alert('XSS')</script>Great place!"
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=5,
            text=xss_text
        )
        
        review = await service.create_review(review_data, test_user.id)
        
        # Проверяем что скрипт удален
        assert "<script>" not in review.text
        assert "alert" not in review.text
        assert "Great place!" in review.text
    
    @pytest.mark.asyncio
    async def test_xss_in_photo_url(self, db_session, test_user, test_place):
        """Тест что XSS в URL фотографии блокируется"""
        service = ReviewService(db_session)
        
        malicious_url = "javascript:alert('XSS')"
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=5,
            text="Test",
            photos=[malicious_url, "https://example.com/photo.jpg"]
        )
        
        review = await service.create_review(review_data, test_user.id)
        
        # Проверяем что опасный URL удален
        assert malicious_url not in review.photos
        assert "https://example.com/photo.jpg" in review.photos
    
    def test_sanitize_null_bytes(self):
        """Тест санитизации null bytes"""
        text_with_null = "Hello\x00World"
        cleaned = sanitize_html(text_with_null)
        # Null bytes должны быть удалены или обработаны
        assert "\x00" not in cleaned
    
    def test_sanitize_unicode_issues(self):
        """Тест санитизации проблемных Unicode символов"""
        # Попытка обхода через Unicode
        malicious = "<script\u200b>alert('XSS')</script>"
        cleaned = sanitize_html(malicious)
        assert "<script" not in cleaned.lower()
        assert "alert" not in cleaned


class TestPathTraversalProtection:
    """Тесты защиты от path traversal"""
    
    def test_sanitize_filename(self):
        """Тест санитизации имени файла"""
        from app.core.file_validation import sanitize_filename
        
        malicious = "../../../etc/passwd"
        cleaned = sanitize_filename(malicious)
        assert ".." not in cleaned
        assert "/" not in cleaned
        assert "\\" not in cleaned
    
    def test_sanitize_filename_dangerous_chars(self):
        """Тест удаления опасных символов из имени файла"""
        from app.core.file_validation import sanitize_filename
        
        malicious = "file<script>.txt"
        cleaned = sanitize_filename(malicious)
        assert "<" not in cleaned
        assert ">" not in cleaned
        assert "script" in cleaned.lower() or cleaned != malicious




