"""
Утилиты для санитизации HTML и защиты от XSS атак
"""
import bleach
from typing import Optional


# Разрешенные HTML теги и атрибуты для безопасного отображения
ALLOWED_TAGS = [
    'p', 'br', 'strong', 'em', 'u', 'b', 'i', 'ul', 'ol', 'li',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'code', 'pre'
]

ALLOWED_ATTRIBUTES = {
    'a': ['href', 'title'],
    'img': ['src', 'alt', 'title', 'width', 'height'],
}

ALLOWED_PROTOCOLS = ['http', 'https', 'mailto']


def sanitize_html(text: Optional[str]) -> Optional[str]:
    """
    Санитизация HTML текста для защиты от XSS атак
    
    Args:
        text: Текст с возможным HTML содержимым
        
    Returns:
        Очищенный от опасных элементов HTML текст
    """
    if text is None:
        return None
    
    if not isinstance(text, str):
        return str(text)
    
    # Удаляем опасные HTML теги и атрибуты
    cleaned = bleach.clean(
        text,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True  # Удаляем неразрешенные теги вместо экранирования
    )
    
    return cleaned


def sanitize_text(text: Optional[str]) -> Optional[str]:
    """
    Полная санитизация текста - удаление всего HTML
    
    Args:
        text: Текст с возможным HTML содержимым
        
    Returns:
        Текст без HTML разметки
    """
    if text is None:
        return None
    
    if not isinstance(text, str):
        return str(text)
    
    # Полностью удаляем HTML
    return bleach.clean(text, tags=[], strip=True)


def sanitize_url(url: str) -> Optional[str]:
    """
    Валидация и санитизация URL
    
    Args:
        url: URL для проверки
        
    Returns:
        Очищенный URL или None если невалидный
    """
    if not url or not isinstance(url, str):
        return None
    
    url = url.strip()
    
    # Проверяем протокол
    if not url.startswith(('http://', 'https://')):
        return None
    
    # Дополнительная проверка через bleach
    cleaned = bleach.clean(url, tags=[], strip=True)
    
    return cleaned if cleaned == url else None




