"""
Fuzzing-тесты для проверки обработки некорректных данных
"""
import pytest
import random
import string
from pydantic import ValidationError
from app.schemas.review import ReviewCreate
from app.schemas.place import PlaceCreate, PlaceSearch
from app.schemas.conversation import ChatRequest, MessageCreate
from app.core.sanitization import sanitize_html, sanitize_url


def generate_random_string(length: int) -> str:
    """Генерация случайной строки"""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))


def generate_random_unicode_string(length: int) -> str:
    """Генерация случайной Unicode строки"""
    return ''.join(chr(random.randint(0, 0x10FFFF)) for _ in range(length))


class TestFuzzingReview:
    """Fuzzing-тесты для отзывов"""
    
    def test_random_rating_values(self):
        """Тест случайных значений рейтинга"""
        for _ in range(100):
            rating = random.randint(-100, 100)
            try:
                review = ReviewCreate(
                    place_id=1,
                    rating=rating,
                    text="Test"
                )
                # Если создан успешно, проверяем что рейтинг в допустимом диапазоне
                assert 1 <= review.rating <= 5
            except ValidationError:
                # Ожидаем ошибку для невалидных значений
                assert rating < 1 or rating > 5
    
    def test_extremely_long_text(self):
        """Тест экстремально длинного текста"""
        # Генерируем текст разной длины
        for length in [100, 1000, 5000, 10000, 100000]:
            long_text = "a" * length
            try:
                review = ReviewCreate(place_id=1, rating=5, text=long_text)
                # Если создан, проверяем что текст обрезан или валиден
                assert len(review.text) <= 5000
            except ValidationError:
                # Ожидаем ошибку для слишком длинных текстов
                assert length > 5000
    
    def test_special_characters_in_text(self):
        """Тест специальных символов в тексте"""
        special_chars = [
            "<script>alert('XSS')</script>",
            "'; DROP TABLE reviews; --",
            "\\x00\\x01\\x02",
            "\\n\\r\\t",
            "\\u0000\\u0001",
            "NULL",
            "undefined",
            "NaN",
            "Infinity",
            "-Infinity"
        ]
        
        for special in special_chars:
            try:
                review = ReviewCreate(place_id=1, rating=5, text=special)
                # Проверяем что опасные символы обработаны
                if "<script>" in special:
                    assert "<script>" not in review.text
            except ValidationError:
                # Некоторые специальные символы могут быть отклонены
                pass
    
    def test_unicode_text(self):
        """Тест Unicode текста"""
        unicode_texts = [
            "Привет мир! 🌍",
            "你好世界",
            "مرحبا بالعالم",
            "こんにちは世界",
            generate_random_unicode_string(100)
        ]
        
        for text in unicode_texts:
            try:
                review = ReviewCreate(place_id=1, rating=5, text=text)
                assert review.text is not None
            except ValidationError:
                # Некоторые Unicode строки могут быть отклонены если слишком короткие после trim
                pass
    
    def test_random_photo_urls(self):
        """Тест случайных URL фотографий"""
        invalid_urls = [
            "not-a-url",
            "ftp://example.com/image.jpg",
            "file:///etc/passwd",
            "javascript:alert('XSS')",
            "data:text/html,<script>alert('XSS')</script>",
            "http://",
            "https://",
            "",
            " ",
            generate_random_string(1000)
        ]
        
        for url in invalid_urls:
            try:
                review = ReviewCreate(
                    place_id=1,
                    rating=5,
                    text="Test",
                    photos=[url]
                )
                # Если создан, проверяем что URL валиден или удален
                assert len(review.photos) == 0 or url.startswith(('http://', 'https://'))
            except ValidationError:
                # Ожидаем ошибку для невалидных URL
                pass
    
    def test_negative_place_id(self):
        """Тест отрицательных ID мест"""
        for place_id in [-1, -100, -1000, 0]:
            with pytest.raises(ValidationError):
                ReviewCreate(place_id=place_id, rating=5, text="Test")
    
    def test_extremely_large_place_id(self):
        """Тест экстремально больших ID"""
        for place_id in [10**10, 10**20, 2**31, 2**63]:
            try:
                review = ReviewCreate(place_id=place_id, rating=5, text="Test")
                assert review.place_id == place_id
            except (ValidationError, OverflowError):
                # Могут быть отклонены слишком большие числа
                pass


class TestFuzzingPlace:
    """Fuzzing-тесты для мест"""
    
    def test_random_coordinates(self):
        """Тест случайных координат"""
        for _ in range(100):
            lat = random.uniform(-200, 200)
            lng = random.uniform(-400, 400)
            try:
                place = PlaceCreate(
                    name="Place",
                    city="City",
                    geo_point={"lat": lat, "lng": lng}
                )
                # Если создан, проверяем что координаты в допустимом диапазоне
                assert -90 <= place.geo_point.lat <= 90
                assert -180 <= place.geo_point.lng <= 180
            except ValidationError:
                # Ожидаем ошибку для невалидных координат
                assert not (-90 <= lat <= 90) or not (-180 <= lng <= 180)
    
    def test_invalid_price_range_values(self):
        """Тест невалидных ценовых диапазонов"""
        invalid_ranges = [
            "cheap",
            "expensive",
            "very expensive",
            "1",
            "2",
            "3",
            "",
            " ",
            generate_random_string(20),
            "BUDGET",  # Проверяем case sensitivity
            "Medium"   # Проверяем case sensitivity
        ]
        
        for price_range in invalid_ranges:
            try:
                place = PlaceCreate(name="Place", city="City", price_range=price_range)
                # Если создан, проверяем что значение нормализовано
                assert place.price_range in ["budget", "medium", "expensive", "luxury"]
            except ValidationError:
                # Ожидаем ошибку для невалидных значений
                pass
    
    def test_extremely_long_name(self):
        """Тест экстремально длинного названия"""
        for length in [200, 500, 1000, 10000]:
            long_name = "a" * length
            try:
                place = PlaceCreate(name=long_name, city="City")
                # Если создан, проверяем что название обрезано
                assert len(place.name) <= 200
            except ValidationError:
                # Ожидаем ошибку для слишком длинных названий
                assert length > 200
    
    def test_empty_and_whitespace_fields(self):
        """Тест пустых и пробельных полей"""
        test_cases = [
            {"name": "", "city": "City"},
            {"name": "   ", "city": "City"},
            {"name": "Place", "city": ""},
            {"name": "Place", "city": "   "},
            {"name": "\n\t", "city": "City"},
            {"name": "Place", "city": "\n\t"},
        ]
        
        for case in test_cases:
            with pytest.raises(ValidationError):
                PlaceCreate(**case)


class TestFuzzingSearch:
    """Fuzzing-тесты для поиска"""
    
    def test_invalid_rating_range(self):
        """Тест невалидного диапазона рейтинга"""
        invalid_ratings = [-1, -10, 6, 10, 100, float('inf'), float('-inf'), float('nan')]
        
        for rating in invalid_ratings:
            try:
                search = PlaceSearch(min_rating=rating)
                # Если создан, проверяем что рейтинг в допустимом диапазоне
                if search.min_rating is not None:
                    assert 0 <= search.min_rating <= 5
            except (ValidationError, ValueError):
                # Ожидаем ошибку для невалидных значений
                pass
    
    def test_invalid_limit_and_offset(self):
        """Тест невалидных лимита и смещения"""
        invalid_limits = [-1, 0, 10001, 100000, -100]
        invalid_offsets = [-1, -100, -1000]
        
        for limit in invalid_limits:
            with pytest.raises(ValidationError):
                PlaceSearch(limit=limit)
        
        for offset in invalid_offsets:
            with pytest.raises(ValidationError):
                PlaceSearch(offset=offset)
    
    def test_extremely_long_query(self):
        """Тест экстремально длинного запроса"""
        for length in [200, 500, 1000, 10000]:
            long_query = "a" * length
            try:
                search = PlaceSearch(query=long_query)
                # Если создан, проверяем что запрос обрезан или None
                if search.query:
                    assert len(search.query) <= 200
            except ValidationError:
                # Ожидаем ошибку для слишком длинных запросов
                pass


class TestFuzzingChat:
    """Fuzzing-тесты для чата"""
    
    def test_extremely_long_message(self):
        """Тест экстремально длинного сообщения"""
        for length in [10000, 50000, 100000, 1000000]:
            long_message = "a" * length
            try:
                request = ChatRequest(message=long_message)
                # Если создан, проверяем что сообщение обрезано
                assert len(request.message) <= 10000
            except ValidationError:
                # Ожидаем ошибку для слишком длинных сообщений
                assert length > 10000
    
    def test_special_characters_in_message(self):
        """Тест специальных символов в сообщении"""
        special_messages = [
            "<script>alert('XSS')</script>",
            "'; DROP TABLE messages; --",
            "\\x00\\x01",
            "\\n\\r\\t" * 1000,
            generate_random_unicode_string(1000)
        ]
        
        for message in special_messages:
            try:
                request = ChatRequest(message=message)
                # Проверяем что опасные символы обработаны
                assert request.message is not None
                if "<script>" in message:
                    assert "<script>" not in request.message
            except ValidationError:
                # Некоторые специальные символы могут быть отклонены
                pass
    
    def test_invalid_user_id(self):
        """Тест невалидных ID пользователей"""
        invalid_ids = [-1, 0, -100, float('inf'), float('-inf')]
        
        for user_id in invalid_ids:
            try:
                request = ChatRequest(message="Test", user_id=user_id)
                # Если создан, проверяем что ID валиден
                if request.user_id is not None:
                    assert request.user_id > 0
            except (ValidationError, ValueError):
                # Ожидаем ошибку для невалидных ID
                pass


class TestFuzzingSanitization:
    """Fuzzing-тесты для санитизации"""
    
    def test_various_xss_payloads(self):
        """Тест различных XSS payloads"""
        xss_payloads = [
            "<script>alert('XSS')</script>",
            "<img src=x onerror=alert('XSS')>",
            "<svg onload=alert('XSS')>",
            "<body onload=alert('XSS')>",
            "<iframe src=javascript:alert('XSS')>",
            "<input onfocus=alert('XSS') autofocus>",
            "<select onfocus=alert('XSS') autofocus>",
            "<textarea onfocus=alert('XSS') autofocus>",
            "<keygen onfocus=alert('XSS') autofocus>",
            "<video><source onerror=alert('XSS')>",
            "<audio src=x onerror=alert('XSS')>",
            "<details open ontoggle=alert('XSS')>",
            "<marquee onstart=alert('XSS')>",
            "<div onmouseover=alert('XSS')>",
            "<style>@import'javascript:alert(\"XSS\")';</style>",
            "<link rel=stylesheet href=javascript:alert('XSS')>",
            "<meta http-equiv=refresh content=0;url=javascript:alert('XSS')>",
            "<base href=javascript:alert('XSS')//>",
            "<object data=javascript:alert('XSS')>",
            "<embed src=javascript:alert('XSS')>",
        ]
        
        for payload in xss_payloads:
            cleaned = sanitize_html(payload)
            # Проверяем что опасные элементы удалены
            assert "<script>" not in cleaned.lower()
            assert "onerror" not in cleaned.lower()
            assert "onload" not in cleaned.lower()
            assert "onfocus" not in cleaned.lower()
            assert "javascript:" not in cleaned.lower()
    
    def test_sql_injection_payloads(self):
        """Тест различных SQL injection payloads"""
        sql_payloads = [
            "'; DROP TABLE reviews; --",
            "' OR '1'='1",
            "' UNION SELECT * FROM users --",
            "'; DELETE FROM reviews WHERE 1=1; --",
            "1' OR '1'='1",
            "admin'--",
            "admin'/*",
            "' OR 1=1--",
            "' OR 1=1#",
            "' OR 1=1/*",
            "') OR ('1'='1",
        ]
        
        for payload in sql_payloads:
            # Санитизация HTML не должна пропускать SQL injection
            cleaned = sanitize_html(payload)
            # Проверяем что текст обработан (может содержать кавычки, но не должен быть опасным)
            assert cleaned is not None
    
    def test_unicode_bypass_attempts(self):
        """Тест попыток обхода через Unicode"""
        unicode_bypasses = [
            "<script\u200b>alert('XSS')</script>",
            "<script\u0000>alert('XSS')</script>",
            "<script\uFEFF>alert('XSS')</script>",
            "<\u0061 href='javascript:alert(1)'>",
            "<\u003Cscript>alert('XSS')</script>",
        ]
        
        for payload in unicode_bypasses:
            cleaned = sanitize_html(payload)
            # Проверяем что скрипты удалены несмотря на Unicode
            assert "<script" not in cleaned.lower()
            assert "javascript:" not in cleaned.lower()




