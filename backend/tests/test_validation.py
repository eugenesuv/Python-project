"""
Unit-тесты для валидации данных в Pydantic схемах
"""
import pytest
from pydantic import ValidationError
from app.schemas.review import ReviewCreate
from app.schemas.place import PlaceCreate, PlaceSearch, GeoPoint
from app.schemas.conversation import MessageCreate, ChatRequest
from app.schemas.user import UserCreate


class TestReviewValidation:
    """Тесты валидации отзывов"""
    
    def test_valid_review(self):
        """Тест валидного отзыва"""
        review = ReviewCreate(
            place_id=1,
            rating=5,
            text="Отличное место!",
            photos=["https://example.com/photo.jpg"]
        )
        assert review.place_id == 1
        assert review.rating == 5
        assert review.text == "Отличное место!"
        assert len(review.photos) == 1
    
    def test_invalid_rating_too_low(self):
        """Тест рейтинга меньше 1"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=0, text="Test")
        assert "greater than or equal to 1" in str(exc_info.value)
    
    def test_invalid_rating_too_high(self):
        """Тест рейтинга больше 5"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=6, text="Test")
        assert "less than or equal to 5" in str(exc_info.value)
    
    def test_invalid_place_id(self):
        """Тест невалидного ID места"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=-1, rating=5, text="Test")
        assert "greater than 0" in str(exc_info.value)
    
    def test_text_too_short(self):
        """Тест слишком короткого текста"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=5, text="ab")
        assert "минимум 3 символа" in str(exc_info.value)
    
    def test_text_too_long(self):
        """Тест слишком длинного текста"""
        long_text = "a" * 5001
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=5, text=long_text)
        assert "5000 символов" in str(exc_info.value)
    
    def test_text_whitespace_only(self):
        """Тест текста только из пробелов"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=5, text="   ")
        assert "минимум 3 символа" in str(exc_info.value)
    
    def test_too_many_photos(self):
        """Тест слишком большого количества фотографий"""
        photos = [f"https://example.com/photo{i}.jpg" for i in range(11)]
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=5, text="Test", photos=photos)
        assert "10 фотографий" in str(exc_info.value)
    
    def test_invalid_photo_url(self):
        """Тест невалидного URL фотографии"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=5, text="Test", photos=["not-a-url"])
        assert "Некорректный URL" in str(exc_info.value)
    
    def test_empty_photo_url(self):
        """Тест пустого URL фотографии"""
        with pytest.raises(ValidationError) as exc_info:
            ReviewCreate(place_id=1, rating=5, text="Test", photos=[""])
        assert "не может быть пустым" in str(exc_info.value)
    
    def test_valid_photo_urls(self):
        """Тест валидных URL фотографий"""
        review = ReviewCreate(
            place_id=1,
            rating=5,
            text="Test",
            photos=[
                "https://example.com/photo.jpg",
                "http://example.com/photo.png"
            ]
        )
        assert len(review.photos) == 2


class TestPlaceValidation:
    """Тесты валидации мест"""
    
    def test_valid_place(self):
        """Тест валидного места"""
        place = PlaceCreate(
            name="Test Place",
            city="Санкт-Петербург",
            address="Test Street 1",
            geo_point=GeoPoint(lat=59.9343, lng=30.3351),
            categories=["ресторан"],
            tags=["итальянская кухня"],
            price_range="medium"
        )
        assert place.name == "Test Place"
        assert place.city == "Санкт-Петербург"
        assert place.geo_point.lat == 59.9343
        assert place.geo_point.lng == 30.3351
    
    def test_empty_name(self):
        """Тест пустого названия"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(name="", city="City")
        assert "не может быть пустым" in str(exc_info.value)
    
    def test_name_too_long(self):
        """Тест слишком длинного названия"""
        long_name = "a" * 201
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(name=long_name, city="City")
        assert "200" in str(exc_info.value)
    
    def test_invalid_price_range(self):
        """Тест невалидного ценового диапазона"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(name="Place", city="City", price_range="invalid")
        assert "должен быть одним из" in str(exc_info.value)
    
    def test_valid_price_ranges(self):
        """Тест валидных ценовых диапазонов"""
        for price_range in ["budget", "medium", "expensive", "luxury"]:
            place = PlaceCreate(name="Place", city="City", price_range=price_range)
            assert place.price_range == price_range
    
    def test_invalid_geo_point_lat(self):
        """Тест невалидной широты"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(
                name="Place",
                city="City",
                geo_point=GeoPoint(lat=91, lng=30)
            )
        assert "90" in str(exc_info.value)
    
    def test_invalid_geo_point_lng(self):
        """Тест невалидной долготы"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(
                name="Place",
                city="City",
                geo_point=GeoPoint(lat=59, lng=181)
            )
        assert "180" in str(exc_info.value)
    
    def test_geo_point_dict(self):
        """Тест geo_point как словаря"""
        place = PlaceCreate(
            name="Place",
            city="City",
            geo_point={"lat": 59.9343, "lng": 30.3351}
        )
        assert place.geo_point.lat == 59.9343
        assert place.geo_point.lng == 30.3351
    
    def test_too_many_categories(self):
        """Тест слишком большого количества категорий"""
        categories = [f"category{i}" for i in range(21)]
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(name="Place", city="City", categories=categories)
        assert "20" in str(exc_info.value)
    
    def test_too_many_tags(self):
        """Тест слишком большого количества тегов"""
        tags = [f"tag{i}" for i in range(51)]
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(name="Place", city="City", tags=tags)
        assert "50" in str(exc_info.value)
    
    def test_empty_category(self):
        """Тест пустой категории"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceCreate(name="Place", city="City", categories=[""])
        assert "не может быть пустым" in str(exc_info.value)


class TestPlaceSearchValidation:
    """Тесты валидации поиска мест"""
    
    def test_valid_search(self):
        """Тест валидного поиска"""
        search = PlaceSearch(
            query="ресторан",
            city="Санкт-Петербург",
            categories=["итальянская кухня"],
            min_rating=4.0,
            limit=10,
            offset=0
        )
        assert search.query == "ресторан"
        assert search.city == "Санкт-Петербург"
        assert search.min_rating == 4.0
    
    def test_invalid_min_rating(self):
        """Тест невалидного минимального рейтинга"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceSearch(min_rating=6.0)
        assert "less than or equal to 5" in str(exc_info.value)
    
    def test_invalid_limit(self):
        """Тест невалидного лимита"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceSearch(limit=0)
        assert "greater than or equal to 1" in str(exc_info.value)
    
    def test_invalid_offset(self):
        """Тест невалидного смещения"""
        with pytest.raises(ValidationError) as exc_info:
            PlaceSearch(offset=-1)
        assert "greater than or equal to 0" in str(exc_info.value)
    
    def test_empty_query_becomes_none(self):
        """Тест что пустой запрос становится None"""
        search = PlaceSearch(query="   ")
        assert search.query is None
    
    def test_too_many_categories(self):
        """Тест слишком большого количества категорий в поиске"""
        categories = [f"cat{i}" for i in range(21)]
        with pytest.raises(ValidationError) as exc_info:
            PlaceSearch(categories=categories)
        assert "20 категорий" in str(exc_info.value)


class TestMessageValidation:
    """Тесты валидации сообщений"""
    
    def test_valid_message(self):
        """Тест валидного сообщения"""
        message = MessageCreate(
            conv_id=1,
            role="user",
            text="Hello, world!"
        )
        assert message.conv_id == 1
        assert message.role == "user"
        assert message.text == "Hello, world!"
    
    def test_invalid_role(self):
        """Тест невалидной роли"""
        with pytest.raises(ValidationError) as exc_info:
            MessageCreate(conv_id=1, role="invalid", text="Test")
        assert "должна быть одной из" in str(exc_info.value)
    
    def test_empty_text(self):
        """Тест пустого текста"""
        with pytest.raises(ValidationError) as exc_info:
            MessageCreate(conv_id=1, role="user", text="")
        assert "не может быть пустым" in str(exc_info.value)
    
    def test_text_too_long(self):
        """Тест слишком длинного текста"""
        long_text = "a" * 10001
        with pytest.raises(ValidationError) as exc_info:
            MessageCreate(conv_id=1, role="user", text=long_text)
        assert "10000 символов" in str(exc_info.value)
    
    def test_invalid_conv_id(self):
        """Тест невалидного ID беседы"""
        with pytest.raises(ValidationError) as exc_info:
            MessageCreate(conv_id=0, role="user", text="Test")
        assert "greater than 0" in str(exc_info.value)


class TestChatRequestValidation:
    """Тесты валидации запросов чата"""
    
    def test_valid_chat_request(self):
        """Тест валидного запроса чата"""
        request = ChatRequest(message="Hello!")
        assert request.message == "Hello!"
    
    def test_empty_message(self):
        """Тест пустого сообщения"""
        with pytest.raises(ValidationError) as exc_info:
            ChatRequest(message="")
        assert "не может быть пустым" in str(exc_info.value)
    
    def test_message_too_long(self):
        """Тест слишком длинного сообщения"""
        long_message = "a" * 10001
        with pytest.raises(ValidationError) as exc_info:
            ChatRequest(message=long_message)
        assert "10000 символов" in str(exc_info.value)
    
    def test_invalid_user_id(self):
        """Тест невалидного ID пользователя"""
        with pytest.raises(ValidationError) as exc_info:
            ChatRequest(message="Test", user_id=0)
        assert "greater than 0" in str(exc_info.value)


class TestUserValidation:
    """Тесты валидации пользователей"""
    
    def test_valid_user(self):
        """Тест валидного пользователя"""
        user = UserCreate(email="test@example.com", password="password123")
        assert user.email == "test@example.com"
        assert user.password == "password123"
    
    def test_invalid_email(self):
        """Тест невалидного email"""
        with pytest.raises(ValidationError):
            UserCreate(email="not-an-email", password="password123")
    
    def test_password_too_short(self):
        """Тест слишком короткого пароля"""
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(email="test@example.com", password="12345")
        assert "6 characters" in str(exc_info.value)
    
    def test_password_too_long(self):
        """Тест слишком длинного пароля"""
        long_password = "a" * 73
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(email="test@example.com", password=long_password)
        assert "72 bytes" in str(exc_info.value)




