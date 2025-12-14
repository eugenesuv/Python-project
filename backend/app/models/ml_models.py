"""
ML модели для модерации контента
"""
import logging
from typing import Dict, Optional, Tuple, Any

# Опциональный импорт torch и transformers
try:
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    torch = None
    AutoTokenizer = None
    AutoModelForSequenceClassification = None

logger = logging.getLogger(__name__)


class ContentModerationModel:
    """ML модель для классификации токсичности, спама и рекламы"""
    
    def __init__(self, model_name: str = "cointegrated/rubert-tiny-toxicity"):
        """
        Инициализация модели
        
        Args:
            model_name: Название модели из HuggingFace
        """
        self.model_name = model_name
        self.tokenizer: Optional[Any] = None
        self.model: Optional[Any] = None
        self.device = "cpu"
        self.is_loaded = False
        
        if TORCH_AVAILABLE and torch is not None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            self._load_model()
        else:
            logger.warning("PyTorch not available. ML moderation will use fallback rules only.")
            self.is_loaded = False
    
    def _load_model(self):
        """Загрузка модели и токенизатора"""
        if not TORCH_AVAILABLE:
            logger.warning("PyTorch not available. Skipping model loading.")
            self.is_loaded = False
            return
            
        try:
            logger.info(f"Loading ML model: {self.model_name}")
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
            self.model.to(self.device)
            self.model.eval()  # Режим оценки
            self.is_loaded = True
            logger.info(f"ML model loaded successfully on {self.device}")
        except Exception as e:
            logger.warning(f"Failed to load ML model: {e}. Using fallback rules.")
            self.is_loaded = False
            # Не выбрасываем исключение, работаем в fallback режиме
    
    def classify(
        self, 
        text: str, 
        confidence_threshold: float = 0.7
    ) -> Dict[str, Any]:
        """
        Классификация текста на токсичность, спам и рекламу
        
        Args:
            text: Текст для классификации
            confidence_threshold: Порог уверенности для автоматического отклонения
            
        Returns:
            Словарь с результатами классификации:
            {
                'is_toxic': bool,
                'is_spam': bool,
                'is_advertisement': bool,
                'toxicity_score': float,
                'spam_score': float,
                'advertisement_score': float,
                'confidence': float,
                'should_reject': bool,
                'reason': str
            }
        """
        if not TORCH_AVAILABLE or not self.is_loaded or not self.model or not self.tokenizer:
            logger.warning("ML model not loaded, using fallback rules")
            return self._fallback_classification(text)
        
        try:
            # Токенизация текста
            inputs = self.tokenizer(
                text,
                return_tensors="pt",
                truncation=True,
                max_length=512,
                padding=True
            ).to(self.device)
            
            # Предсказание модели
            with torch.no_grad():
                outputs = self.model(**inputs)
                logits = outputs.logits
                probabilities = torch.softmax(logits, dim=-1)
            
            # Извлекаем вероятности (конвертируем tensor в список)
            probs = probabilities[0].cpu().tolist()
            
            # Для модели rubert-tiny-toxicity: обычно бинарная классификация
            # 0 - нетоксичный, 1 - токсичный
            if len(probs) == 2:
                toxicity_score = float(probs[1])
                is_toxic = toxicity_score >= confidence_threshold
            else:
                # Если модель возвращает один выход, используем его как токсичность
                toxicity_score = float(probs[0]) if len(probs) == 1 else 0.5
                is_toxic = toxicity_score >= confidence_threshold
            
            # Дополнительные эвристики для спама и рекламы
            spam_score = self._detect_spam(text, toxicity_score)
            advertisement_score = self._detect_advertisement(text)
            
            is_spam = spam_score >= confidence_threshold
            is_advertisement = advertisement_score >= confidence_threshold
            
            # Максимальная уверенность среди всех классов
            max_confidence = max(toxicity_score, spam_score, advertisement_score)
            
            # Определяем, нужно ли отклонить
            should_reject = is_toxic or is_spam or is_advertisement
            reason_parts = []
            if is_toxic:
                reason_parts.append(f"toxicity ({toxicity_score:.2f})")
            if is_spam:
                reason_parts.append(f"spam ({spam_score:.2f})")
            if is_advertisement:
                reason_parts.append(f"advertisement ({advertisement_score:.2f})")
            
            reason = "ML-detected: " + ", ".join(reason_parts) if reason_parts else "clean"
            
            return {
                'is_toxic': is_toxic,
                'is_spam': is_spam,
                'is_advertisement': is_advertisement,
                'toxicity_score': toxicity_score,
                'spam_score': spam_score,
                'advertisement_score': advertisement_score,
                'confidence': max_confidence,
                'should_reject': should_reject,
                'reason': reason
            }
            
        except Exception as e:
            logger.error(f"Error during ML classification: {e}")
            return self._fallback_classification(text)
    
    def _detect_spam(self, text: str, toxicity_score: float) -> float:
        """
        Определение спама на основе эвристик
        
        Args:
            text: Текст для анализа
            toxicity_score: Оценка токсичности от модели
            
        Returns:
            Оценка спама от 0 до 1
        """
        text_lower = text.lower()
        
        # Признаки спама
        spam_indicators = [
            'купить', 'продать', 'скидка', 'акция', 'бесплатно',
            'звоните', 'телефон', 'whatsapp', 'telegram',
            'http://', 'https://', 'www.', '.ru', '.com',
            'реклама', 'промо', 'промокод'
        ]
        
        spam_count = sum(1 for indicator in spam_indicators if indicator in text_lower)
        
        # Слишком много ссылок или контактов
        url_count = text_lower.count('http') + text_lower.count('www.')
        contact_count = text_lower.count('@') + text_lower.count('телефон')
        
        # Очень короткий текст с признаками спама
        is_short_spam = len(text.strip()) < 20 and spam_count > 0
        
        # Комбинируем признаки
        spam_score = min(1.0, (
            (spam_count * 0.15) +
            (min(url_count, 3) * 0.2) +
            (min(contact_count, 2) * 0.15) +
            (toxicity_score * 0.3) +
            (0.5 if is_short_spam else 0)
        ))
        
        return float(spam_score)
    
    def _detect_advertisement(self, text: str) -> float:
        """
        Определение рекламы на основе эвристик
        
        Args:
            text: Текст для анализа
            
        Returns:
            Оценка рекламы от 0 до 1
        """
        text_lower = text.lower()
        
        # Признаки рекламы
        ad_indicators = [
            'реклама', 'рекламная', 'промо', 'промо-акция',
            'специальное предложение', 'только сегодня',
            'уникальное предложение', 'не упустите',
            'заказать', 'оформить заказ', 'доставка',
            'скидка', 'распродажа', 'акция'
        ]
        
        ad_count = sum(1 for indicator in ad_indicators if indicator in text_lower)
        
        # Наличие ссылок и контактов усиливает вероятность рекламы
        has_links = 'http' in text_lower or 'www.' in text_lower
        has_contacts = '@' in text_lower or 'телефон' in text_lower
        
        advertisement_score = min(1.0, (
            (ad_count * 0.2) +
            (0.3 if has_links else 0) +
            (0.2 if has_contacts else 0)
        ))
        
        return float(advertisement_score)
    
    def _fallback_classification(self, text: str) -> Dict[str, any]:
        """
        Fallback классификация на основе простых правил
        
        Args:
            text: Текст для классификации
            
        Returns:
            Результаты классификации
        """
        text_lower = text.lower().strip()
        
        # Простые правила
        toxic_words = ["spam", "реклама", "мошенничество", "обман", "развод"]
        is_toxic = any(word in text_lower for word in toxic_words)
        
        # Спам: слишком короткий текст или признаки спама
        spam_keywords = ["купить", "продать", "скидка", "бесплатно", "звоните"]
        is_spam = len(text_lower) < 10 or any(word in text_lower for word in spam_keywords)
        
        # Реклама
        ad_keywords = ["реклама", "промо", "акция", "специальное предложение"]
        is_advertisement = any(word in text_lower for word in ad_keywords)
        
        reason_parts = []
        if is_toxic:
            reason_parts.append("toxic")
        if is_spam:
            reason_parts.append("spam")
        if is_advertisement:
            reason_parts.append("ad")
        
        reason = "Fallback rules: " + ", ".join(reason_parts) if reason_parts else "clean"
        
        return {
            'is_toxic': is_toxic,
            'is_spam': is_spam,
            'is_advertisement': is_advertisement,
            'toxicity_score': 0.8 if is_toxic else 0.1,
            'spam_score': 0.8 if is_spam else 0.1,
            'advertisement_score': 0.8 if is_advertisement else 0.1,
            'confidence': 0.8 if (is_toxic or is_spam or is_advertisement) else 0.1,
            'should_reject': is_toxic or is_spam or is_advertisement,
            'reason': reason
        }


# Глобальный экземпляр модели (singleton)
_moderation_model: Optional[ContentModerationModel] = None


def get_moderation_model() -> ContentModerationModel:
    """
    Получить глобальный экземпляр модели модерации (singleton)
    
    Returns:
        Экземпляр ContentModerationModel
    """
    global _moderation_model
    if _moderation_model is None:
        # Модель сама обработает ошибки и перейдет в fallback режим
        _moderation_model = ContentModerationModel()
    return _moderation_model

