from typing import Optional, List, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json
import logging
from app.schemas.conversation import ChatResponse, ConversationCreate, MessageCreate, MessageResponse
from app.models.conversation import Conversation, Message
from app.services.llm_service import LLMService
from app.services.place_service import PlaceService
from app.services.recommendation_service import RecommendationService
from app.schemas.place import PlaceSearch

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.llm_service = LLMService(db)
        self.place_service = PlaceService(db)
        self.rec_service = RecommendationService(db)
    
    async def process_chat_message(
        self,
        message: str,
        user_id: Optional[int] = None,
        conversation_id: Optional[int] = None
    ) -> ChatResponse:
        """Обработка сообщения в диалоге"""
        
        # Создаем или получаем conversation
        if not conversation_id:
            new_conv = Conversation(user_id=user_id)
            self.db.add(new_conv)
            await self.db.commit()
            await self.db.refresh(new_conv)
            conversation_id = new_conv.id
        
        # Сохраняем сообщение пользователя
        user_message = Message(conv_id=conversation_id, role="user", text=message)
        self.db.add(user_message)
        await self.db.commit()
        
        # Извлекаем интенты из сообщения
        intent_data = await self._extract_intents(message)
        
        # Ищем места
        search_params = PlaceSearch(
            query=intent_data.get("query"),
            city=intent_data.get("city"),
            categories=intent_data.get("categories"),
            price_range=intent_data.get("price_range"),
            limit=5
        )
        
        places = await self.place_service.search_places(search_params)
        
        # Если мест не найдено, пробуем найти популярные места
        if not places:
            # Пробуем поиск без фильтров, только по городу
            if intent_data.get("city"):
                fallback_params = PlaceSearch(
                    city=intent_data.get("city"),
                    limit=10
                )
                places = await self.place_service.search_places(fallback_params)
            # Если и это не помогло, берем просто популярные места
            if not places:
                fallback_params = PlaceSearch(limit=10)
                places = await self.place_service.search_places(fallback_params)
        
        # Формируем контекст для LLM
        places_context = []
        for place in places:
            places_context.append({
                "id": place.id,
                "name": place.name,
                "city": place.city,
                "address": place.address or "",
                "categories": place.categories or [],
                "tags": place.tags or [],
                "rating": round(place.avg_rating or 0, 1),
                "description": (place.description or "")[:200]  # Ограничиваем длину описания
            })
        
        # Генерируем ответ через LLM
        system_prompt = """Ты помощник для рекомендации мест отдыха и развлечений в Санкт-Петербурге. 
        Ты получаешь список мест из базы данных и должен дать дружелюбный, полезный ответ пользователю.
        ВАЖНО: Если в списке есть места - обязательно рекомендую их, называя конкретные названия и объясняя, почему они подходят.
        Если мест нет или их мало - объясни это дружелюбно и предложи уточнить запрос."""
        
        if places_context:
            user_prompt = f"""Пользователь ищет: {message}

Доступные места из базы данных:
{json.dumps(places_context, ensure_ascii=False, indent=2)}

Обязательно порекомендуй конкретные места из списка, назови их имена и объясни, почему они подходят под запрос пользователя. Будь дружелюбным и конкретным."""
        else:
            user_prompt = f"""Пользователь ищет: {message}

К сожалению, в базе данных пока нет мест, подходящих под этот запрос.

Объясни это дружелюбно и предложи пользователю уточнить запрос или попробовать другой поиск."""
        
        llm_messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        try:
            llm_response = await self.llm_service.chat_completion(llm_messages)
            response_text = llm_response.get("content", "Извините, не могу обработать запрос.")
            
            # Проверяем, есть ли ошибка в ответе
            if llm_response.get("error"):
                error_msg = response_text
                # Если это ошибка конфигурации, даем более понятное сообщение
                if "not configured" in error_msg.lower() or "api_key" in error_msg.lower():
                    response_text = "Извините, сервис AI не настроен. Пожалуйста, обратитесь к администратору."
                else:
                    response_text = f"Извините, произошла ошибка при обработке запроса: {error_msg}"
            
            # Проверяем, что ответ не пустой и не содержит только сообщение об ошибке конфигурации
            if not response_text or response_text.startswith("LLM service is not configured"):
                response_text = "Извините, сервис AI не настроен. Пожалуйста, обратитесь к администратору."
        except Exception as e:
            # Логируем ошибку для отладки
            logger.error(f"Error in chat completion: {str(e)}", exc_info=True)
            response_text = f"Извините, произошла ошибка при обработке запроса. Попробуйте еще раз."
        
        # Сохраняем ответ ассистента
        assistant_message = Message(conv_id=conversation_id, role="assistant", text=response_text)
        self.db.add(assistant_message)
        await self.db.commit()
        
        return ChatResponse(
            response=response_text,
            conversation_id=conversation_id,
            recommended_places=[p.dict() for p in places],
            explanation=f"Найдено {len(places)} мест по вашему запросу"
        )
    
    async def _extract_intents(self, message: str) -> Dict:
        """Извлечение интентов из сообщения (rule-based + LLM)"""
        message_lower = message.lower()
        
        intents = {
            "query": None,
            "city": None,
            "categories": [],
            "price_range": None
        }
        
        # Простое извлечение через правила
        cities = ["москва", "санкт-петербург", "петербург", "спб", "питер"]
        for city in cities:
            if city in message_lower:
                intents["city"] = "Санкт-Петербург" if city in ["санкт-петербург", "петербург", "спб", "питер"] else "Москва"
                break
        
        categories_keywords = {
            "бар": ["бар", "паб", "пивная", "пиво"],
            "ресторан": ["ресторан", "кафе", "бистро", "кофе", "кофейня", "кофейный", "кафешка", "еда", "поесть", "обед", "ужин", "завтрак"],
            "клуб": ["клуб", "дискотека", "танцы", "ночной клуб"],
            "кино": ["кино", "кинотеатр", "фильм", "сеанс"],
            "театр": ["театр", "спектакль", "постановка"],
            "музей": ["музей", "галерея", "выставка"],
            "парк": ["парк", "сквер", "прогулка", "отдых на природе"]
        }
        
        for category, keywords in categories_keywords.items():
            if any(kw in message_lower for kw in keywords):
                intents["categories"].append(category)
        
        price_keywords = {
            "budget": ["дешево", "бюджет", "недорого", "эконом"],
            "medium": ["средний", "умеренный"],
            "expensive": ["дорого", "премиум"],
            "luxury": ["люкс", "элитный"]
        }
        
        for price_range, keywords in price_keywords.items():
            if any(kw in message_lower for kw in keywords):
                intents["price_range"] = price_range
                break
        
        # Если не нашли категории, но есть ключевые слова, используем их как query
        if not intents["categories"]:
            # Извлекаем ключевые слова из запроса
            important_words = [word for word in message_lower.split() if len(word) > 3]
            if important_words:
                intents["query"] = " ".join(important_words[:3])  # Берем первые 3 значимых слова
            else:
                intents["query"] = message
        
        return intents

