import hashlib
import json
import asyncio
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
import redis
import openai
import google.generativeai as genai
from app.core.config import settings
from app.models.llm_cache import LLMCache

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self, db: AsyncSession):
        self.db = db
        
        # Определяем провайдера: приоритет Gemini если ключ есть и доступен, иначе OpenAI
        gemini_available = False
        if settings.GEMINI_API_KEY:
            try:
                genai.configure(api_key=settings.GEMINI_API_KEY)
                # Проверяем доступность Gemini API
                try:
                    models = genai.list_models()
                    self.available_gemini_models = []
                    for m in models:
                        if 'generateContent' in m.supported_generation_methods:
                            model_name = m.name.replace("models/", "") if m.name.startswith("models/") else m.name
                            self.available_gemini_models.append(model_name)
                    if self.available_gemini_models:
                        gemini_available = True
                        logger.info(f"Gemini API доступен. Модели: {self.available_gemini_models}")
                    else:
                        logger.warning("Gemini API ключ настроен, но модели недоступны")
                except Exception as e:
                    error_msg = str(e).lower()
                    if "location is not supported" in error_msg:
                        logger.warning("Gemini API недоступен в вашем регионе. Переключаюсь на OpenAI (если настроен).")
                    else:
                        logger.warning(f"Gemini API недоступен: {e}")
            except Exception as e:
                logger.warning(f"Ошибка настройки Gemini API: {e}")
        
        if gemini_available:
            self.gemini_client = genai
            self.provider = "gemini"
            self.openai_client = None
        elif settings.OPENAI_API_KEY:
            self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            self.gemini_client = None
            self.provider = "openai"
            logger.info("Используется OpenAI API")
        else:
            self.openai_client = None
            self.gemini_client = None
            self.provider = None
            logger.warning("Ни Gemini, ни OpenAI API не настроены или недоступны")
    
    def _generate_cache_key(self, query: str, context: Optional[Dict] = None, model: str = None, params: Optional[Dict] = None) -> str:
        """Генерация ключа кэша"""
        # Определяем модель по умолчанию в зависимости от провайдера
        if not model:
            if self.provider == "gemini":
                model = settings.GEMINI_MODEL
            else:
                model = settings.OPENAI_MODEL
        
        key_data = {
            "query": query.lower().strip(),
            "context": context or {},
            "model": model,
            "params": params or {}
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(key_str.encode()).hexdigest()
    
    async def _get_from_cache(self, cache_key: str) -> Optional[Dict]:
        """Получить из кэша (Redis + DB)"""
        # Сначала проверяем Redis
        cached = redis_client.get(f"llm_cache:{cache_key}")
        if cached:
            return json.loads(cached)
        
        # Затем проверяем БД
        result = await self.db.execute(
            select(LLMCache).where(
                LLMCache.key == cache_key,
                LLMCache.ttl_until > datetime.utcnow()
            )
        )
        cache_row = result.scalar_one_or_none()
        if cache_row:
            # Сохраняем в Redis для быстрого доступа
            redis_client.setex(
                f"llm_cache:{cache_key}",
                settings.LLM_CACHE_TTL,
                json.dumps(cache_row.answer_json)
            )
            return cache_row.answer_json
        
        return None
    
    async def _save_to_cache(self, cache_key: str, answer: Dict, ttl_seconds: int = None):
        """Сохранить в кэш"""
        ttl_seconds = ttl_seconds or settings.LLM_CACHE_TTL
        ttl_until = datetime.utcnow() + timedelta(seconds=ttl_seconds)
        
        # Сохраняем в Redis
        redis_client.setex(
            f"llm_cache:{cache_key}",
            ttl_seconds,
            json.dumps(answer)
        )
        
        # Сохраняем в БД
        await self.db.execute(
            text("""
            INSERT INTO llm_cache (key, answer_json, ttl_until)
            VALUES (:key, :answer_json, :ttl_until)
            ON CONFLICT (key) DO UPDATE
            SET answer_json = :answer_json, ttl_until = :ttl_until
            """),
            {
                "key": cache_key,
                "answer_json": json.dumps(answer),
                "ttl_until": ttl_until
            }
        )
        await self.db.commit()
    
    async def generate_embedding(self, text: str) -> Optional[list]:
        """Генерация эмбеддинга через OpenAI"""
        if not self.openai_client:
            return None
        
        try:
            response = await self.openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"Error generating embedding: {e}")
            return None
    
    def _convert_messages_for_gemini(self, messages: list) -> str:
        """Конвертация сообщений OpenAI формата в промпт для Gemini"""
        prompt_parts = []
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "system":
                # System сообщения добавляем в начало как инструкцию
                prompt_parts.insert(0, f"Инструкция: {content}\n\n")
            elif role == "user":
                prompt_parts.append(f"Пользователь: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Ассистент: {content}")
        
        return "\n".join(prompt_parts)
    
    async def chat_completion(
        self,
        messages: list,
        context: Optional[Dict] = None,
        model: str = None,
        temperature: float = 0.7,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """Запрос к LLM с кэшированием (поддержка OpenAI и Gemini)"""
        
        # Определяем модель по умолчанию
        if not model:
            if self.provider == "gemini":
                model = settings.GEMINI_MODEL
            else:
                model = settings.OPENAI_MODEL
        
        # Формируем ключ кэша
        query_text = messages[-1]["content"] if messages else ""
        cache_key = self._generate_cache_key(query_text, context, model, {"temperature": temperature})
        
        # Проверяем кэш
        if use_cache:
            cached = await self._get_from_cache(cache_key)
            if cached:
                return cached
        
        # Проверяем наличие провайдера
        if not self.provider:
            return {
                "content": "Сервис AI не настроен. Пожалуйста, настройте GEMINI_API_KEY или OPENAI_API_KEY в файле .env. Примечание: Gemini API может быть недоступен в некоторых регионах - используйте OpenAI или VPN.",
                "model": model,
                "cached": False,
                "error": True
            }
        
        try:
            if self.provider == "gemini":
                # Используем Gemini
                prompt = self._convert_messages_for_gemini(messages)
                
                # Создаем модель Gemini
                # Используем первую доступную модель из списка
                model_to_use = None
                
                # Пробуем использовать указанную модель
                if hasattr(self, 'available_gemini_models') and self.available_gemini_models:
                    # Используем первую доступную модель
                    model_to_use = self.available_gemini_models[0]
                    logger.info(f"Using available Gemini model: {model_to_use}")
                else:
                    # Если список моделей пуст, пробуем стандартные имена
                    # Попробуем разные варианты
                    model_candidates = [
                        "gemini-1.0-pro",
                        "gemini-pro", 
                        "gemini-1.5-pro",
                        "gemini-1.5-flash"
                    ]
                    
                    model_to_use = None
                    for candidate in model_candidates:
                        try:
                            # Пробуем создать модель для проверки
                            test_model = self.gemini_client.GenerativeModel(candidate)
                            model_to_use = candidate
                            logger.info(f"Found working Gemini model: {model_to_use}")
                            break
                        except:
                            continue
                    
                    if not model_to_use:
                        raise Exception("No working Gemini model found. Please check your API key and model access.")
                
                gemini_model = self.gemini_client.GenerativeModel(
                    model_to_use,
                    generation_config={
                        "temperature": temperature,
                    }
                )
                
                # Генерируем ответ (синхронный вызов в отдельном потоке)
                def generate_sync():
                    response = gemini_model.generate_content(prompt)
                    return response.text if hasattr(response, 'text') else str(response)
                
                content = await asyncio.to_thread(generate_sync)
                
                result = {
                    "content": content,
                    "model": model,
                    "cached": False
                }
            else:
                # Используем OpenAI
                response = await self.openai_client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature
                )
                
                result = {
                    "content": response.choices[0].message.content,
                    "model": model,
                    "cached": False
                }
            
            # Сохраняем в кэш
            if use_cache:
                await self._save_to_cache(cache_key, result)
            
            return result
        except Exception as e:
            # Логируем ошибку для отладки
            logger.error(f"Error in LLM chat_completion: {str(e)}", exc_info=True)
            
            # Возвращаем более понятное сообщение об ошибке
            error_msg = str(e)
            if "unsupported_country" in error_msg.lower() or "location is not supported" in error_msg.lower():
                error_msg = "AI сервисы недоступны в вашем регионе. Решения: 1) Используйте VPN, 2) Настройте прокси-сервер, 3) Используйте другой API провайдер, доступный в вашем регионе."
            elif "api_key" in error_msg.lower() or "authentication" in error_msg.lower():
                error_msg = "Ошибка аутентификации в сервисе AI. Проверьте настройки API ключа в файле .env"
            elif "quota" in error_msg.lower() or "limit" in error_msg.lower():
                error_msg = "Превышен лимит запросов к сервису AI. Попробуйте позже или обновите тарифный план."
            elif "connection" in error_msg.lower() or "timeout" in error_msg.lower():
                error_msg = "Не удалось подключиться к сервису AI. Проверьте подключение к интернету."
            elif "404" in error_msg or "not found" in error_msg.lower():
                error_msg = "Модель AI не найдена. Проверьте настройки модели в конфигурации."
            
            return {
                "content": f"Извините, произошла ошибка: {error_msg}",
                "model": model,
                "cached": False,
                "error": True
            }
    
    async def summarize_reviews(self, reviews: list) -> Dict[str, Any]:
        """Суммаризация отзывов через LLM"""
        if not reviews:
            return {"summary": "", "pros": [], "cons": []}
        
        # Формируем промпт для суммаризации
        reviews_text = "\n\n".join([
            f"Рейтинг: {r.get('rating', 'N/A')}/5\nОтзыв: {r.get('text', '')}"
            for r in reviews[:20]  # Ограничиваем количество
        ])
        
        prompt = f"""Проанализируй следующие отзывы о месте и создай краткую сводку.

Отзывы:
{reviews_text}

Создай:
1. Краткую сводку (2-3 предложения)
2. Список основных плюсов (3-5 пунктов)
3. Список основных минусов (3-5 пунктов)

Ответ в формате JSON:
{{
    "summary": "краткая сводка",
    "pros": ["плюс1", "плюс2"],
    "cons": ["минус1", "минус2"]
}}"""
        
        messages = [
            {"role": "system", "content": "Ты помощник для анализа отзывов. Отвечай только валидным JSON."},
            {"role": "user", "content": prompt}
        ]
        
        response = await self.chat_completion(messages, use_cache=True)
        
        try:
            # Пытаемся распарсить JSON из ответа
            content = response["content"]
            # Извлекаем JSON из markdown code blocks если есть
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            result = json.loads(content)
            return result
        except:
            # Если не удалось распарсить, возвращаем простую сводку
            return {
                "summary": response["content"][:200],
                "pros": [],
                "cons": []
            }

