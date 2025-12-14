import time
import logging
from typing import Optional, Callable, Tuple
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
import redis
from app.core.config import settings
from app.core.security import decode_access_token
from app.models.enums import UserRole

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware для ограничения частоты запросов через Redis.
    
    Лимиты:
    - Публичные эндпоинты: 60 запросов/минуту (по IP)
    - Аутентифицированные: 120 запросов/минуту (по user_id)
    - Админские: 300 запросов/минуту (по user_id)
    """
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        
        # Лимиты (запросов в минуту)
        self.public_limit = settings.RATE_LIMIT_PUBLIC_PER_MINUTE
        self.authenticated_limit = settings.RATE_LIMIT_AUTHENTICATED_PER_MINUTE
        self.admin_limit = settings.RATE_LIMIT_ADMIN_PER_MINUTE
        
        # Исключения из rate limiting
        self.excluded_paths = {
            "/",
            "/health",
            "/docs",
            "/openapi.json",
            "/redoc"
        }
    
    def _get_client_ip(self, request: Request) -> str:
        """Получить IP адрес клиента"""
        # Проверяем заголовки прокси
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Берем первый IP из списка
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()
        
        # Если нет заголовков прокси, используем прямой IP
        if request.client:
            return request.client.host
        
        return "unknown"
    
    def _get_user_from_token(self, request: Request) -> Optional[dict]:
        """Получить информацию о пользователе из токена без запроса к БД"""
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return None
        
        try:
            # Извлекаем токен из заголовка "Bearer <token>"
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
            else:
                return None
            
            payload = decode_access_token(token)
            if payload is None:
                return None
            
            return payload
        except Exception as e:
            logger.debug(f"Error decoding token: {e}")
            return None
    
    def _is_admin_endpoint(self, path: str) -> bool:
        """Проверить, является ли эндпоинт админским"""
        return path.startswith("/api/v1/admin")
    
    def _is_authenticated_endpoint(self, path: str) -> bool:
        """Проверить, требует ли эндпоинт аутентификации"""
        # Админские эндпоинты требуют аутентификации
        if self._is_admin_endpoint(path):
            return True
        
        # Эндпоинты, которые обычно требуют аутентификации
        auth_paths = [
            "/api/v1/auth/me",
            "/api/v1/moderation",
        ]
        
        return any(path.startswith(auth_path) for auth_path in auth_paths)
    
    def _get_rate_limit_key(self, request: Request, user_payload: Optional[dict] = None) -> Tuple[str, int]:
        """
        Определить ключ для rate limiting и лимит.
        
        Returns:
            tuple: (key, limit) - ключ для Redis и лимит запросов в минуту
        """
        path = request.url.path
        
        # Проверяем админские эндпоинты
        if self._is_admin_endpoint(path):
            if user_payload:
                user_id = user_payload.get("sub")
                user_role = user_payload.get("role")
                if user_id:
                    # Если пользователь админ, используем админский лимит
                    if user_role == UserRole.ADMIN.value:
                        return f"rate_limit:admin:{user_id}", self.admin_limit
                    # Если не админ, но пытается обратиться к админскому эндпоинту,
                    # используем обычный лимит для аутентифицированных
                    return f"rate_limit:user:{user_id}", self.authenticated_limit
            # Если нет токена для админского эндпоинта, используем IP с публичным лимитом
            ip = self._get_client_ip(request)
            return f"rate_limit:public:ip:{ip}", self.public_limit
        
        # Проверяем аутентифицированные эндпоинты
        if user_payload:
            user_id = user_payload.get("sub")
            user_role = user_payload.get("role")
            if user_id:
                # Проверяем роль пользователя из токена
                if user_role == UserRole.ADMIN.value:
                    return f"rate_limit:admin:{user_id}", self.admin_limit
                else:
                    return f"rate_limit:user:{user_id}", self.authenticated_limit
        
        # Публичные эндпоинты - используем IP
        ip = self._get_client_ip(request)
        return f"rate_limit:public:ip:{ip}", self.public_limit
    
    def _check_rate_limit(self, key: str, limit: int) -> Tuple[bool, int, int]:
        """
        Проверить rate limit через Redis.
        
        Использует sliding window log алгоритм.
        
        Returns:
            tuple: (allowed, remaining, retry_after)
                - allowed: разрешен ли запрос
                - remaining: оставшееся количество запросов
                - retry_after: секунд до следующего разрешенного запроса
        """
        current_time = time.time()
        window_start = current_time - 60  # Окно в 60 секунд
        
        # Получаем все запросы в окне
        pipe = self.redis_client.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)  # Удаляем старые записи
        pipe.zcard(key)  # Считаем текущие запросы
        pipe.zadd(key, {str(current_time): current_time})  # Добавляем текущий запрос
        pipe.expire(key, 60)  # Устанавливаем TTL
        results = pipe.execute()
        
        current_count = results[1]  # Количество запросов после очистки
        
        if current_count >= limit:
            # Превышен лимит
            # Находим время самого старого запроса в окне
            oldest_request = self.redis_client.zrange(key, 0, 0, withscores=True)
            if oldest_request:
                oldest_time = oldest_request[0][1]
                retry_after = int(60 - (current_time - oldest_time)) + 1
            else:
                retry_after = 60
            
            # Удаляем только что добавленный запрос, так как он превысил лимит
            self.redis_client.zrem(key, str(current_time))
            
            return False, 0, retry_after
        
        # Запрос разрешен
        remaining = max(0, limit - current_count - 1)
        return True, remaining, 0
    
    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Обработка запроса с проверкой rate limit"""
        
        # Пропускаем исключенные пути
        if request.url.path in self.excluded_paths:
            return await call_next(request)
        
        try:
            # Получаем информацию о пользователе из токена
            user_payload = self._get_user_from_token(request)
            
            # Определяем ключ и лимит
            key, limit = self._get_rate_limit_key(request, user_payload)
            
            # Проверяем rate limit
            allowed, remaining, retry_after = self._check_rate_limit(key, limit)
            
            if not allowed:
                # Превышен лимит - логируем и возвращаем 429
                client_ip = self._get_client_ip(request)
                user_id = user_payload.get("sub") if user_payload else None
                logger.warning(
                    f"Rate limit exceeded: path={request.url.path}, "
                    f"ip={client_ip}, user_id={user_id}, limit={limit}"
                )
                
                response = JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": "Too many requests. Please try again later.",
                        "retry_after": retry_after
                    }
                )
                response.headers["Retry-After"] = str(retry_after)
                response.headers["X-RateLimit-Limit"] = str(limit)
                response.headers["X-RateLimit-Remaining"] = "0"
                return response
            
            # Запрос разрешен - продолжаем
            response = await call_next(request)
            
            # Добавляем заголовки с информацией о лимитах
            response.headers["X-RateLimit-Limit"] = str(limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            
            return response
            
        except redis.RedisError as e:
            # Если Redis недоступен, логируем ошибку и пропускаем запрос
            logger.error(f"Redis error in rate limiting: {e}")
            return await call_next(request)
        except Exception as e:
            # При любой другой ошибке логируем и пропускаем запрос
            logger.error(f"Error in rate limiting middleware: {e}", exc_info=True)
            return await call_next(request)

