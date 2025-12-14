"""
Утилиты для валидации загружаемых файлов
"""
from typing import Optional, List, Tuple
import os
import struct


# Разрешенные типы файлов (MIME types)
ALLOWED_IMAGE_TYPES = [
    'image/jpeg',
    'image/jpg',
    'image/png',
    'image/gif',
    'image/webp'
]

ALLOWED_DOCUMENT_TYPES = [
    'application/pdf',
    'application/msword',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'text/plain'
]

# Максимальные размеры файлов (в байтах)
MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_DOCUMENT_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB (общий лимит)

# Расширения файлов
ALLOWED_IMAGE_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
ALLOWED_DOCUMENT_EXTENSIONS = ['.pdf', '.doc', '.docx', '.txt']


class FileValidationError(Exception):
    """Исключение для ошибок валидации файлов"""
    pass


def validate_file_size(file_content: bytes, max_size: int = MAX_FILE_SIZE) -> Tuple[bool, Optional[str]]:
    """
    Валидация размера файла
    
    Args:
        file_content: Содержимое файла в байтах
        max_size: Максимальный размер в байтах
        
    Returns:
        Tuple[bool, Optional[str]]: (валиден, сообщение об ошибке)
    """
    if len(file_content) == 0:
        return False, "Файл пустой"
    
    if len(file_content) > max_size:
        size_mb = max_size / (1024 * 1024)
        return False, f"Размер файла превышает {size_mb} MB"
    
    return True, None


def detect_file_type(file_content: bytes) -> Optional[str]:
    """
    Определение типа файла по магическим байтам (заголовкам)
    
    Args:
        file_content: Содержимое файла в байтах
        
    Returns:
        MIME тип файла или None
    """
    if len(file_content) < 4:
        return None
    
    # JPEG: FF D8 FF
    if file_content[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    
    # PNG: 89 50 4E 47
    if file_content[:4] == b'\x89PNG':
        return 'image/png'
    
    # GIF: 47 49 46 38
    if file_content[:4] == b'GIF8':
        return 'image/gif'
    
    # WEBP: RIFF...WEBP
    if file_content[:4] == b'RIFF' and len(file_content) > 12:
        if file_content[8:12] == b'WEBP':
            return 'image/webp'
    
    # PDF: %PDF
    if file_content[:4] == b'%PDF':
        return 'application/pdf'
    
    # DOC: D0 CF 11 E0 (Microsoft Office)
    if file_content[:4] == b'\xd0\xcf\x11\xe0':
        return 'application/msword'
    
    # DOCX: PK (ZIP archive with Office Open XML)
    if file_content[:2] == b'PK':
        # Проверяем наличие файла [Content_Types].xml в ZIP
        if b'[Content_Types].xml' in file_content[:1024]:
            return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    
    # Plain text (проверка на ASCII/UTF-8)
    try:
        file_content[:1024].decode('utf-8')
        return 'text/plain'
    except:
        pass
    
    return None


def validate_file_type(file_content: bytes, allowed_types: List[str], file_extension: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """
    Валидация типа файла по магическим байтам и расширению
    
    Args:
        file_content: Содержимое файла в байтах
        allowed_types: Список разрешенных MIME типов
        file_extension: Расширение файла (опционально, для дополнительной проверки)
        
    Returns:
        Tuple[bool, Optional[str]]: (валиден, сообщение об ошибке)
    """
    try:
        # Определяем тип файла по магическим байтам
        detected_type = detect_file_type(file_content)
        
        # Проверяем расширение, если тип не определен
        if not detected_type and file_extension:
            file_extension = file_extension.lower()
            if file_extension in ALLOWED_IMAGE_EXTENSIONS:
                # Пытаемся определить тип изображения
                detected_type = detect_file_type(file_content)
            elif file_extension in ALLOWED_DOCUMENT_EXTENSIONS:
                # Пытаемся определить тип документа
                detected_type = detect_file_type(file_content)
        
        if not detected_type:
            return False, "Не удалось определить тип файла"
        
        if detected_type not in allowed_types:
            return False, f"Тип файла {detected_type} не разрешен. Разрешенные типы: {', '.join(allowed_types)}"
        
        # Дополнительная проверка по расширению
        if file_extension:
            file_extension = file_extension.lower()
            if detected_type.startswith('image/'):
                if file_extension not in ALLOWED_IMAGE_EXTENSIONS:
                    return False, f"Расширение {file_extension} не соответствует типу изображения"
            elif detected_type.startswith('application/') or detected_type.startswith('text/'):
                if file_extension not in ALLOWED_DOCUMENT_EXTENSIONS:
                    return False, f"Расширение {file_extension} не соответствует типу документа"
        
        return True, None
    except Exception as e:
        return False, f"Ошибка при определении типа файла: {str(e)}"


def validate_image_file(file_content: bytes, filename: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """
    Валидация изображения
    
    Args:
        file_content: Содержимое файла в байтах
        filename: Имя файла (опционально)
        
    Returns:
        Tuple[bool, Optional[str]]: (валиден, сообщение об ошибке)
    """
    # Проверка размера
    is_valid, error = validate_file_size(file_content, MAX_IMAGE_SIZE)
    if not is_valid:
        return False, error
    
    # Определяем расширение
    extension = None
    if filename:
        _, extension = os.path.splitext(filename)
    
    # Проверка типа
    is_valid, error = validate_file_type(file_content, ALLOWED_IMAGE_TYPES, extension)
    if not is_valid:
        return False, error
    
    return True, None


def validate_document_file(file_content: bytes, filename: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """
    Валидация документа
    
    Args:
        file_content: Содержимое файла в байтах
        filename: Имя файла (опционально)
        
    Returns:
        Tuple[bool, Optional[str]]: (валиден, сообщение об ошибке)
    """
    # Проверка размера
    is_valid, error = validate_file_size(file_content, MAX_DOCUMENT_SIZE)
    if not is_valid:
        return False, error
    
    # Определяем расширение
    extension = None
    if filename:
        _, extension = os.path.splitext(filename)
    
    # Проверка типа
    is_valid, error = validate_file_type(file_content, ALLOWED_DOCUMENT_TYPES, extension)
    if not is_valid:
        return False, error
    
    return True, None


def validate_file_extension(filename: str, allowed_extensions: List[str]) -> Tuple[bool, Optional[str]]:
    """
    Валидация расширения файла
    
    Args:
        filename: Имя файла
        allowed_extensions: Список разрешенных расширений
        
    Returns:
        Tuple[bool, Optional[str]]: (валиден, сообщение об ошибке)
    """
    if not filename:
        return False, "Имя файла не может быть пустым"
    
    _, extension = os.path.splitext(filename)
    extension = extension.lower()
    
    if extension not in allowed_extensions:
        return False, f"Расширение {extension} не разрешено. Разрешенные: {', '.join(allowed_extensions)}"
    
    return True, None


def sanitize_filename(filename: str) -> str:
    """
    Санитизация имени файла для безопасности
    
    Args:
        filename: Исходное имя файла
        
    Returns:
        Очищенное имя файла
    """
    # Удаляем путь, оставляем только имя файла
    filename = os.path.basename(filename)
    
    # Удаляем опасные символы
    dangerous_chars = ['/', '\\', '..', '<', '>', ':', '"', '|', '?', '*']
    for char in dangerous_chars:
        filename = filename.replace(char, '_')
    
    # Ограничиваем длину
    name, ext = os.path.splitext(filename)
    if len(name) > 100:
        name = name[:100]
    
    return name + ext

