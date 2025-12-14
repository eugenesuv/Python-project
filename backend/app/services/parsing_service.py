from typing import List, Dict, Optional
import re
import json
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from bs4 import BeautifulSoup
import httpx
from playwright.async_api import async_playwright
from telethon import TelegramClient
from telethon.errors import ChannelPrivateError, UsernameNotOccupiedError, FloodWaitError
from telethon.tl.types import Message, MessageMediaPhoto, MessageMediaDocument
from app.schemas.place import PlaceCreate
from app.services.place_service import PlaceService
from app.core.config import settings


class ParsingService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.place_service = PlaceService(db)
        
        # Стандартные категории для нормализации
        self.category_mapping = {
            'ресторан': 'ресторан',
            'кафе': 'кафе',
            'бар': 'бар',
            'клуб': 'клуб',
            'паб': 'бар',
            'пивная': 'бар',
            'кофейня': 'кафе',
            'бистро': 'кафе',
            'столовая': 'кафе',
            'пиццерия': 'ресторан',
            'суши': 'ресторан',
            'стейк-хаус': 'ресторан',
            'кальянная': 'бар',
            'лаунж': 'бар',
            'дискотека': 'клуб',
            'ночной клуб': 'клуб',
        }
    
    def _normalize_tags(self, raw_tags) -> List[str]:
        """Нормализация тегов"""
        tags = []
        if isinstance(raw_tags, str):
            raw_tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif not isinstance(raw_tags, list):
            raw_tags = []
        
        for tag in raw_tags:
            try:
                if tag and isinstance(tag, str):
                    tag_clean = tag.strip()
                    if tag_clean and tag_clean not in tags:
                        tags.append(tag_clean)
            except Exception:
                continue
        
        return tags
    
    async def check_duplicate(self, name: str, address: Optional[str] = None) -> bool:
        """Проверка на дубликаты по названию и адресу"""
        query = "SELECT COUNT(*) FROM places WHERE name = :name AND is_active = true"
        params = {"name": name}
        
        if address:
            query += " AND address = :address"
            params["address"] = address
        
        result = await self.db.execute(text(query), params)
        count = result.scalar()
        return count > 0
    
    async def normalize_place_data(self, raw_data: Dict) -> Optional[PlaceCreate]:
        """Нормализация данных о месте"""
        name = raw_data.get("name", "").strip()
        if not name:
            return None
        
        city = raw_data.get("city", "Санкт-Петербург")
        if city:
            city = str(city).strip()
        else:
            city = "Санкт-Петербург"
        
        address = raw_data.get("address")
        if address:
            address = str(address).strip()
        else:
            address = ""
        
        # Нормализация категорий
        categories = []
        raw_categories = raw_data.get("categories", [])
        if isinstance(raw_categories, str):
            raw_categories = [c.strip() for c in raw_categories.split(",") if c.strip()]
        elif not isinstance(raw_categories, list):
            raw_categories = []
        
        for cat in raw_categories:
            try:
                if not cat or not isinstance(cat, str):
                    continue
                # Очищаем категорию от лишней информации (рейтинг, адрес, числа и т.д.)
                cat_clean = cat.strip()
                # Удаляем числа, рейтинги, адреса и другую парсинг инфу
                cat_clean = re.sub(r'\d+[.,]\d+', '', cat_clean)  # Удаляем рейтинги типа "5.0"
                cat_clean = re.sub(r'\d+', '', cat_clean)  # Удаляем числа
                cat_clean = re.sub(r'рейтинг|rating|открыто|open|до|до\s*\d+:\d+', '', cat_clean, flags=re.IGNORECASE)  # Удаляем слова про рейтинг и время
                cat_clean = re.sub(r'просп\.|ул\.|д\.|корп\.', '', cat_clean, flags=re.IGNORECASE)  # Удаляем части адресов
                cat_clean = re.sub(r'[^\w\s-]', '', cat_clean)  # Удаляем спецсимволы кроме дефисов
                cat_clean = ' '.join(cat_clean.split())  # Удаляем лишние пробелы
                cat_clean = cat_clean.strip()
                
                if not cat_clean or len(cat_clean) < 2:
                    continue
                
                cat_lower = cat_clean.lower()
                if not cat_lower:
                    continue
                # Ищем в маппинге
                normalized = self.category_mapping.get(cat_lower, cat_lower)
                # Проверяем, что нормализованная категория не слишком длинная (не парсинг инфо)
                if normalized and len(normalized) < 50 and normalized not in categories:
                    categories.append(normalized)
            except Exception as e:
                print(f"Ошибка обработки категории '{cat}': {e}")
                continue
        
        # Если категорий нет, пытаемся определить по названию/описанию
        if not categories:
            text_to_check = (name + " " + raw_data.get("description", "")).lower()
            for key, value in self.category_mapping.items():
                if key in text_to_check:
                    if value not in categories:
                        categories.append(value)
        
        # Если все еще нет категорий, ставим "другое"
        if not categories:
            categories = ["другое"]
        
        # Нормализация price_range
        price_range = raw_data.get("price_range", "").lower()
        if price_range in ["budget", "бюджет", "дешево", "недорого"]:
            price_range = "budget"
        elif price_range in ["medium", "средний", "средне"]:
            price_range = "medium"
        elif price_range in ["expensive", "дорого", "премиум"]:
            price_range = "expensive"
        elif price_range in ["luxury", "люкс"]:
            price_range = "luxury"
        else:
            price_range = None
        
        # Парсинг геокоординат
        geo_point = raw_data.get("geo_point")
        if geo_point is not None:
            if isinstance(geo_point, str):
                try:
                    parsed = json.loads(geo_point)
                    # Валидация структуры geo_point
                    if isinstance(parsed, dict) and ("lat" in parsed or "lng" in parsed):
                        geo_point = parsed
                    else:
                        geo_point = None
                except (json.JSONDecodeError, ValueError, TypeError) as e:
                    print(f"Ошибка парсинга geo_point: {e}")
                    geo_point = None
            elif isinstance(geo_point, dict):
                # Проверяем, что это валидный geo_point
                if "lat" in geo_point or "lng" in geo_point:
                    geo_point = geo_point
                else:
                    geo_point = None
            else:
                geo_point = None
        else:
            geo_point = None
        
        # Парсинг часов работы
        hours_json = raw_data.get("hours_json")
        if hours_json is not None:
            if isinstance(hours_json, str):
                try:
                    parsed = json.loads(hours_json)
                    # Валидация структуры hours_json
                    if isinstance(parsed, dict):
                        hours_json = parsed
                    else:
                        hours_json = None
                except (json.JSONDecodeError, ValueError, TypeError) as e:
                    print(f"Ошибка парсинга hours_json: {e}")
                    hours_json = None
            elif isinstance(hours_json, dict):
                hours_json = hours_json
            else:
                hours_json = None
        else:
            hours_json = None
        
        # Унификация описания
        description_parts = []
        raw_description = raw_data.get("description") or ""
        if raw_description:
            raw_description = str(raw_description).strip()
        else:
            raw_description = ""
        
        # Если есть исходное описание, добавляем его
        if raw_description:
            # Очищаем от лишних символов и форматируем
            clean_desc = raw_description.replace("\n", " ").replace("\r", " ").strip()
            # Ограничиваем длину описания
            if len(clean_desc) > 500:
                clean_desc = clean_desc[:500] + "..."
            if clean_desc:
                description_parts.append(clean_desc)
        
        # Добавляем информацию о категориях, если описание короткое
        if len(description_parts) == 0 or len(description_parts[0]) < 50:
            if categories:
                cat_text = ", ".join(categories)
                if cat_text:
                    description_parts.append(f"Категории: {cat_text}")
        
        # Формируем финальное описание
        final_description = ". ".join(description_parts) if description_parts else None
        
        return PlaceCreate(
            name=name,
            city=city,
            address=address if address else None,
            geo_point=geo_point,
            categories=categories if categories else ["другое"],
            tags=self._normalize_tags(raw_data.get("tags", [])),
            price_range=price_range,
            hours_json=hours_json,
            description=final_description,
            source="web_parsed"
        )
    
    async def parse_yandex_maps_search(self, query: str, city: str = "Санкт-Петербург", limit: int = 50) -> List[Dict]:
        """Парсинг через поиск Яндекс.Карт (через веб-интерфейс) - улучшенная версия"""
        places = []
        
        try:
            print(f"Запуск парсинга Яндекс.Карт для запроса: '{query}' в городе {city}")
            try:
                async with async_playwright() as p:
                    browser = await p.chromium.launch(
                        headless=True,
                        args=[
                            '--disable-blink-features=AutomationControlled',
                            '--disable-dev-shm-usage',
                            '--no-sandbox'
                        ]
                    )
                context = await browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    viewport={"width": 1920, "height": 1080},
                    locale="ru-RU",
                    timezone_id="Europe/Moscow"
                )
                page = await context.new_page()
                
                # Поиск на Яндекс.Картах с URL-кодированием
                import urllib.parse
                encoded_query = urllib.parse.quote(f"{query} {city}")
                search_url = f"https://yandex.ru/maps/?text={encoded_query}"
                print(f"Открываю URL: {search_url}")
                
                try:
                    await page.goto(search_url, wait_until="networkidle", timeout=60000)
                except:
                    await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
                
                await asyncio.sleep(4)  # Даем время на загрузку карты и результатов
                
                # Ждем загрузки результатов - пробуем разные селекторы
                selectors_to_try = [
                    ".search-snippet-view",
                    "[class*='search-snippet-view']",
                    "[class*='search-snippet']",
                    "[data-testid*='search']",
                    ".search-business-snippet-view",
                    ".business-card-snippet-view"
                ]
                
                found_results = False
                for selector in selectors_to_try:
                    try:
                        await page.wait_for_selector(selector, timeout=5000)
                        print(f"Найдены результаты с селектором: {selector}")
                        found_results = True
                        break
                    except:
                        continue
                
                if not found_results:
                    print("Пробую альтернативный метод - ищу любые элементы списка")
                    await asyncio.sleep(2)
                
                # Прокручиваем и загружаем больше результатов
                scroll_attempts = min(limit // 10 + 5, 20)  # Больше прокруток для большего лимита
                last_count = 0
                stable_count = 0
                
                for i in range(scroll_attempts):
                    # Прокручиваем список результатов
                    await page.evaluate("""
                        const sidebar = document.querySelector('[class*="sidebar"]') || 
                                       document.querySelector('[class*="search"]') ||
                                       document.querySelector('[class*="list"]');
                        if (sidebar) {
                            sidebar.scrollTop = sidebar.scrollHeight;
                        } else {
                            window.scrollTo(0, document.body.scrollHeight);
                        }
                    """)
                    await asyncio.sleep(1.5)
                    
                    # Проверяем, появились ли новые элементы
                    current_snippets = await page.query_selector_all("[class*='snippet'], [class*='card'], [class*='item']")
                    current_count = len(current_snippets)
                    
                    if current_count == last_count:
                        stable_count += 1
                        if stable_count >= 3:  # Если 3 раза подряд одинаковое количество
                            print(f"Достигнут предел результатов после {i+1} прокруток")
                            break
                    else:
                        stable_count = 0
                        last_count = current_count
                    
                    if i % 5 == 0:
                        print(f"Прокрутка {i+1}/{scroll_attempts}, найдено элементов: {current_count}")
                
                # Извлекаем данные - пробуем разные селекторы
                all_selectors = [
                    ".search-snippet-view",
                    "[class*='search-snippet-view']",
                    "[class*='search-snippet']",
                    "[class*='business-card']",
                    "[class*='snippet-view']",
                    "[data-testid*='search']",
                    "[class*='search-business']"
                ]
                
                snippets = []
                for selector in all_selectors:
                    snippets = await page.query_selector_all(selector)
                    if snippets:
                        print(f"Найдено {len(snippets)} элементов с селектором: {selector}")
                        break
                
                if not snippets:
                    # Последняя попытка - ищем любые карточки
                    snippets = await page.query_selector_all("[class*='card'], [class*='item'], [class*='snippet']")
                    print(f"Найдено {len(snippets)} элементов (общий поиск)")
                
                print(f"Всего найдено {len(snippets)} элементов для парсинга")
                
                for idx, snippet in enumerate(snippets[:limit]):
                    try:
                        # Название - пробуем разные селекторы
                        name = ""
                        name_selectors = [
                            ".search-snippet-title",
                            "[class*='snippet-title']",
                            "[class*='title']",
                            "h2", "h3", "h4",
                            "[class*='name']",
                            "a[class*='title']"
                        ]
                        
                        for name_sel in name_selectors:
                            name_elem = await snippet.query_selector(name_sel)
                            if name_elem:
                                try:
                                    name = (await name_elem.inner_text()).strip()
                                    if name:
                                        break
                                except:
                                    continue
                        
                        # Пропускаем, если нет названия
                        if not name:
                            continue
                        
                        # Адрес
                        address = ""
                        address_selectors = [
                            ".search-snippet-subtitle",
                            "[class*='snippet-subtitle']",
                            "[class*='address']",
                            "[class*='subtitle']",
                            "[class*='location']"
                        ]
                        
                        for addr_sel in address_selectors:
                            address_elem = await snippet.query_selector(addr_sel)
                            if address_elem:
                                try:
                                    address = (await address_elem.inner_text()).strip()
                                    if address:
                                        break
                                except:
                                    continue
                        
                        # Категория
                        category = ""
                        category_selectors = [
                            ".search-snippet-category",
                            "[class*='category']",
                            "[class*='type']",
                            "[class*='tag']"
                        ]
                        
                        for cat_sel in category_selectors:
                            category_elem = await snippet.query_selector(cat_sel)
                            if category_elem:
                                try:
                                    raw_category = (await category_elem.inner_text()).strip()
                                    if raw_category:
                                        # Очищаем категорию от парсинг инфы
                                        category = re.sub(r'\d+[.,]\d+', '', raw_category)  # Удаляем рейтинги
                                        category = re.sub(r'\d+', '', category)  # Удаляем числа
                                        category = re.sub(r'рейтинг|rating|открыто|open|до|до\s*\d+:\d+', '', category, flags=re.IGNORECASE)
                                        category = re.sub(r'просп\.|ул\.|д\.|корп\.', '', category, flags=re.IGNORECASE)
                                        category = re.sub(r'[^\w\s-]', '', category)
                                        category = ' '.join(category.split()).strip()
                                        # Берем только первые слова (до 30 символов) - это должна быть категория
                                        if len(category) > 30:
                                            category = category[:30].strip()
                                        if category and len(category) >= 2:
                                            break
                                except:
                                    continue
                        
                        # Рейтинг
                        rating = ""
                        rating_selectors = [
                            ".search-business-rating-badge",
                            "[class*='rating']",
                            "[aria-label*='рейтинг']",
                            "[class*='stars']"
                        ]
                        
                        for rating_sel in rating_selectors:
                            rating_elem = await snippet.query_selector(rating_sel)
                            if rating_elem:
                                try:
                                    rating_attr = await rating_elem.get_attribute("aria-label")
                                    if rating_attr:
                                        rating = rating_attr
                                        break
                                    rating_text = await rating_elem.inner_text()
                                    if rating_text:
                                        rating = rating_text.strip()
                                        break
                                except:
                                    continue
                        
                        # Формируем описание
                        desc_parts = []
                        if category:
                            desc_parts.append(f"Тип заведения: {category}")
                        if rating:
                            desc_parts.append(f"Рейтинг: {rating}")
                        
                        places.append({
                            "name": name,
                            "address": address,
                            "city": city,
                            "categories": [category] if category else [],
                            "description": ". ".join(desc_parts) if desc_parts else None,
                            "source": "yandex_maps"
                        })
                        print(f"  [{idx+1}] Найдено место: {name}")
                    except Exception as e:
                        print(f"Ошибка при парсинге элемента {idx}: {e}")
                        continue
                
                    await browser.close()
                print(f"Парсинг Яндекс.Карт завершен. Найдено мест: {len(places)}")
            except Exception as playwright_error:
                print(f"⚠️  Playwright недоступен: {playwright_error}")
                print("Используем альтернативный метод парсинга через HTTP запросы")
            # Альтернативный метод - парсинг через HTTP (менее надежный, но работает без Playwright)
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    search_url = f"https://yandex.ru/maps/?text={query} {city}"
                    response = await client.get(search_url, headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    })
                    if response.status_code == 200:
                        soup = BeautifulSoup(response.text, 'html.parser')
                        # Пробуем найти места в HTML
                        cards = soup.find_all("div", class_=re.compile("search|snippet|card"))
                        for card in cards[:limit]:
                            try:
                                name_elem = card.find("a", class_=re.compile("title|name"))
                                if name_elem:
                                    name = name_elem.get_text(strip=True)
                                    if name and len(name) > 2:
                                        places.append({
                                            "name": name,
                                            "address": "",
                                            "city": city,
                                            "categories": [],
                                            "description": None,
                                            "source": "yandex_maps"
                                        })
                            except:
                                continue
            except Exception as http_error:
                print(f"Ошибка альтернативного метода: {http_error}")
        except Exception as e:
            print(f"Ошибка при парсинге Яндекс.Карт: {e}")
            import traceback
            traceback.print_exc()
        
        return places
    
    async def parse_afisha_ru(self, city: str = "spb", limit: int = 50) -> List[Dict]:
        """Парсинг Афиши (afisha.ru) - улучшенная версия"""
        places = []
        
        try:
            print(f"Запуск парсинга Афиши для города: {city}")
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                # Пробуем разные URL
                urls_to_try = [
                    f"https://www.afisha.ru/{city}/restaurants/",
                    f"https://www.afisha.ru/{city}/places/restaurants/",
                    f"https://www.afisha.ru/spb/places/restaurants/"
                ]
                
                for url in urls_to_try:
                    try:
                        response = await client.get(url, headers={
                            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                            "Accept-Language": "ru-RU,ru;q=0.9"
                        })
                        
                        if response.status_code == 200:
                            soup = BeautifulSoup(response.text, 'html.parser')
                            
                            # Ищем карточки мест - пробуем разные селекторы
                            cards = []
                            card_selectors = [
                                ("div", {"class": re.compile("card|restaurant|place")}),
                                ("article", {}),
                                ("div", {"class": re.compile("item|listing")}),
                                ("a", {"class": re.compile("card|link")})
                            ]
                            
                            for tag, attrs in card_selectors:
                                cards = soup.find_all(tag, attrs)
                                if cards:
                                    print(f"Найдено {len(cards)} карточек с селектором {tag}")
                                    break
                            
                            for card in cards[:limit]:
                                try:
                                    # Название
                                    name = ""
                                    name_selectors = [
                                        ("a", {"class": re.compile("title|name|heading")}),
                                        ("h2", {}),
                                        ("h3", {}),
                                        ("div", {"class": re.compile("title")}),
                                        ("span", {"class": re.compile("name")})
                                    ]
                                    
                                    for tag, attrs in name_selectors:
                                        name_elem = card.find(tag, attrs)
                                        if name_elem:
                                            try:
                                                name = name_elem.get_text(strip=True)
                                                if name:
                                                    break
                                            except:
                                                continue
                                    
                                    if not name:
                                        continue
                                    
                                    # Адрес
                                    address = ""
                                    address_selectors = [
                                        ("span", {"class": re.compile("address|location")}),
                                        ("div", {"class": re.compile("address")}),
                                        ("p", {"class": re.compile("address")})
                                    ]
                                    
                                    for tag, attrs in address_selectors:
                                        address_elem = card.find(tag, attrs)
                                        if address_elem:
                                            try:
                                                address = address_elem.get_text(strip=True)
                                                if address:
                                                    break
                                            except:
                                                continue
                                    
                                    # Категория
                                    category = ""
                                    category_elem = card.find("span", {"class": re.compile("category|type|tag")})
                                    if category_elem:
                                        try:
                                            raw_category = category_elem.get_text(strip=True)
                                            if raw_category:
                                                # Очищаем категорию от парсинг инфы
                                                category = re.sub(r'\d+[.,]\d+', '', raw_category)
                                                category = re.sub(r'\d+', '', category)
                                                category = re.sub(r'рейтинг|rating|открыто|open|до|до\s*\d+:\d+', '', category, flags=re.IGNORECASE)
                                                category = re.sub(r'просп\.|ул\.|д\.|корп\.', '', category, flags=re.IGNORECASE)
                                                category = re.sub(r'[^\w\s-]', '', category)
                                                category = ' '.join(category.split()).strip()
                                                if len(category) > 30:
                                                    category = category[:30].strip()
                                        except:
                                            pass
                                    
                                    # Описание
                                    description = ""
                                    desc_elem = card.find("p", {"class": re.compile("description|text|about")})
                                    if desc_elem:
                                        try:
                                            description = desc_elem.get_text(strip=True)
                                            if len(description) > 500:
                                                description = description[:500] + "..."
                                        except:
                                            pass
                                    
                                    places.append({
                                        "name": name,
                                        "address": address if address else None,
                                        "city": "Санкт-Петербург",
                                        "categories": [category] if category else [],
                                        "description": description if description else None,
                                        "source": "afisha_ru"
                                    })
                                except Exception as e:
                                    print(f"Ошибка при парсинге карточки Афиши: {e}")
                                    continue
                            
                            if places:
                                break
                    except Exception as e:
                        print(f"Ошибка при запросе к {url}: {e}")
                        continue
        except Exception as e:
            print(f"Ошибка при парсинге Афиши: {e}")
        
        print(f"Парсинг Афиши завершен. Найдено мест: {len(places)}")
        return places
    
    async def parse_zoon_ru(self, query: str = "рестораны", city: str = "spb", limit: int = 50) -> List[Dict]:
        """Парсинг Zoon.ru"""
        places = []
        
        # Маппинг кодов городов для Zoon
        city_mapping = {
            "msk": "msk",
            "spb": "spb",
            "nsk": "nsk",
            "ekb": "ekb",
            "kzn": "kzn",
            "nnv": "nn",
            "che": "che",
            "sam": "sam",
            "omsk": "omsk",
            "rnd": "rnd",
            "ufa": "ufa",
            "krasnoyarsk": "krasnoyarsk",
            "voronezh": "voronezh",
            "perm": "perm",
            "volgograd": "volgograd",
            "krasnodar": "krasnodar",
            "saratov": "saratov",
            "tyumen": "tyumen",
            "tolyatti": "tolyatti",
            "izhevsk": "izhevsk",
        }
        zoon_city = city_mapping.get(city, city)
        
        try:
            print(f"Запуск парсинга Zoon.ru для запроса '{query}' в городе: {zoon_city}")
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                # Zoon.ru использует поиск
                search_url = f"https://{zoon_city}.zoon.ru/search/?query={query}"
                print(f"Запрос к Zoon.ru: {search_url}")
                
                response = await client.get(search_url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "ru-RU,ru;q=0.9"
                })
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Ищем карточки заведений - пробуем разные селекторы
                    cards = []
                    card_patterns = [
                        ("div", {"class": re.compile("minicard|item|company|organization")}),
                        ("article", {"class": re.compile("card|item|company")}),
                        ("a", {"class": re.compile("company|organization|link")}),
                        ("div", {"class": re.compile("search-item|result-item")}),
                        ("div", {"data-id": True}),
                        ("li", {"class": re.compile("item|result")})
                    ]
                    
                    for tag, attrs in card_patterns:
                        cards = soup.find_all(tag, attrs)
                        if cards:
                            print(f"Найдено {len(cards)} карточек на Zoon.ru с селектором {tag}")
                            break
                    
                    if not cards:
                        # Последняя попытка - ищем любые ссылки с названиями
                        all_links = soup.find_all("a", href=re.compile("/company|/organization"))
                        cards = all_links[:limit]
                        print(f"Найдено {len(cards)} ссылок на Zoon.ru (альтернативный метод)")
                    
                    for card in cards[:limit]:
                        try:
                            # Название
                            name = ""
                            name_elem = card.find("a", class_=re.compile("title|name|heading|company"))
                            if not name_elem:
                                name_elem = card.find("h2") or card.find("h3") or card.find("span", class_=re.compile("title"))
                            if name_elem:
                                try:
                                    name = name_elem.get_text(strip=True)
                                except:
                                    pass
                            
                            if not name:
                                continue
                            
                            # Адрес
                            address = ""
                            address_elem = card.find("span", class_=re.compile("address|location|street"))
                            if not address_elem:
                                address_elem = card.find("div", class_=re.compile("address"))
                            if address_elem:
                                try:
                                    address = address_elem.get_text(strip=True)
                                except:
                                    pass
                            
                            # Категория
                            category = ""
                            category_elem = card.find("span", class_=re.compile("category|type|rubric"))
                            if category_elem:
                                try:
                                    raw_category = category_elem.get_text(strip=True)
                                    if raw_category:
                                        # Очищаем категорию от парсинг инфы
                                        category = re.sub(r'\d+[.,]\d+', '', raw_category)
                                        category = re.sub(r'\d+', '', category)
                                        category = re.sub(r'рейтинг|rating|открыто|open|до|до\s*\d+:\d+', '', category, flags=re.IGNORECASE)
                                        category = re.sub(r'просп\.|ул\.|д\.|корп\.', '', category, flags=re.IGNORECASE)
                                        category = re.sub(r'[^\w\s-]', '', category)
                                        category = ' '.join(category.split()).strip()
                                        if len(category) > 30:
                                            category = category[:30].strip()
                                except:
                                    pass
                            
                            # Рейтинг
                            rating = ""
                            rating_elem = card.find("span", class_=re.compile("rating|stars|score"))
                            if rating_elem:
                                try:
                                    rating = rating_elem.get_text(strip=True)
                                except:
                                    pass
                            
                            # Описание
                            description = ""
                            desc_elem = card.find("div", class_=re.compile("description|text|about"))
                            if desc_elem:
                                try:
                                    description = desc_elem.get_text(strip=True)
                                    if len(description) > 500:
                                        description = description[:500] + "..."
                                except:
                                    pass
                            
                            # Формируем описание
                            desc_parts = []
                            if category:
                                desc_parts.append(f"Категория: {category}")
                            if rating:
                                desc_parts.append(f"Рейтинг: {rating}")
                            if description:
                                desc_parts.append(description)
                            
                            places.append({
                                "name": name,
                                "address": address if address else None,
                                "city": "Санкт-Петербург",
                                "categories": [category] if category else [],
                                "description": ". ".join(desc_parts) if desc_parts else None,
                                "source": "zoon_ru"
                            })
                            print(f"  Найдено место: {name}")
                        except Exception as e:
                            print(f"Ошибка при парсинге карточки Zoon: {e}")
                            continue
        except Exception as e:
            print(f"Ошибка при парсинге Zoon.ru: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"Парсинг Zoon.ru завершен. Найдено мест: {len(places)}")
        return places
    
    async def parse_kudago(self, query: str = "restaurants", city: str = "spb", limit: int = 50) -> List[Dict]:
        """Парсинг KudaGo (kudago.com)"""
        places = []
        
        # Маппинг запросов на категории KudaGo API
        # KudaGo API использует числовые ID категорий или строковые названия
        query_to_category = {
            "рестораны": "restaurants",
            "бары": "bar",
            "клубы": "night-club",
            "кафе": "cafe",
            "restaurants": "restaurants",
            "bars": "bar",
            "bar": "bar",
            "clubs": "night-club",
            "night-club": "night-club",
            "cafe": "cafe",
            "пабы": "bar",
            "кофейни": "cafe",
            "пиццерия": "restaurants",
            "суши": "restaurants",
            "стейк-хаус": "restaurants",
            "паб": "bar",
            "пивная": "bar",
            "бистро": "cafe",
            "кофейня": "cafe"
        }
        
        # Определяем категорию по запросу
        category = query_to_category.get(query.lower(), "restaurants")
        
        try:
            print(f"Запуск парсинга KudaGo для запроса '{query}' (категория: {category}) в городе: {city}")
            async with httpx.AsyncClient(timeout=30.0) as client:
                # API KudaGo - используем пагинацию для получения большего количества мест
                all_places = []
                page = 1
                page_size = min(100, limit)  # Максимум 100 на страницу
                
                while len(all_places) < limit:
                    url = f"https://kudago.com/public-api/v1.4/places/?location={city}&categories={category}&page_size={page_size}&page={page}"
                print(f"Запрос к API: {url}")
                
                try:
                    response = await client.get(url, headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    })
                    
                    print(f"Статус ответа KudaGo API: {response.status_code}")
                    
                    if response.status_code == 200:
                        data = response.json()
                        results = data.get("results", [])
                        print(f"Получено {len(results)} результатов из KudaGo API")
                        
                        for item in results:
                            try:
                                name = item.get("title", "")
                                if not name or not isinstance(name, str):
                                    continue
                                name = name.strip()
                                if not name:
                                    continue
                                
                                # Преобразуем категории из KudaGo в наш формат
                                categories = []
                                kudago_categories = item.get("categories", [])
                                if isinstance(kudago_categories, list) and len(kudago_categories) > 0:
                                    for cat in kudago_categories:
                                        try:
                                            if isinstance(cat, dict):
                                                cat_name = cat.get("name", "")
                                                if cat_name and isinstance(cat_name, str):
                                                    categories.append(cat_name.lower().strip())
                                            elif isinstance(cat, str):
                                                categories.append(cat.lower().strip())
                                        except Exception as e:
                                            print(f"Ошибка обработки категории: {e}")
                                            continue
                                
                                if not categories:
                                    categories = [category]
                                
                                # Формируем описание из данных KudaGo
                                kudago_desc = item.get("description") or ""
                                if kudago_desc:
                                    kudago_desc = str(kudago_desc).strip()
                                    # Если описание слишком длинное, обрезаем
                                    if len(kudago_desc) > 500:
                                        kudago_desc = kudago_desc[:500] + "..."
                                else:
                                    kudago_desc = ""
                                
                                # Обработка адреса
                                address = item.get("address") or ""
                                if address:
                                    address = str(address).strip()
                                
                                # Обработка геокоординат
                                geo_point = None
                                coords = item.get("coords")
                                if coords and isinstance(coords, dict):
                                    try:
                                        lat = coords.get("lat")
                                        lon = coords.get("lon") or coords.get("lng")
                                        if lat is not None and lon is not None:
                                            # Проверяем, что это числа
                                            try:
                                                lat_float = float(lat)
                                                lon_float = float(lon)
                                                geo_point = {
                                                    "lat": lat_float,
                                                    "lng": lon_float
                                                }
                                            except (ValueError, TypeError):
                                                geo_point = None
                                    except Exception as e:
                                        print(f"Ошибка обработки координат: {e}")
                                        geo_point = None
                                
                                # Обработка тегов
                                tags = []
                                raw_tags = item.get("tags", [])
                                if isinstance(raw_tags, list):
                                    for tag in raw_tags:
                                        try:
                                            if isinstance(tag, str):
                                                tags.append(tag.strip())
                                        except Exception:
                                            continue
                                
                                places.append({
                                    "name": name,
                                    "address": address if address else None,
                                    "city": "Санкт-Петербург",
                                    "categories": categories,
                                    "description": kudago_desc if kudago_desc else None,
                                    "geo_point": geo_point,
                                    "tags": tags,
                                    "source": "kudago"
                                })
                                print(f"  Найдено место: {name}")
                            except Exception as e:
                                print(f"Ошибка при обработке элемента KudaGo: {e}")
                                import traceback
                                traceback.print_exc()
                                continue
                    else:
                        print(f"KudaGo API вернул статус {response.status_code}: {response.text[:200]}")
                except Exception as api_error:
                    print(f"Ошибка при запросе к KudaGo API: {api_error}")
                    import traceback
                    traceback.print_exc()
        except Exception as e:
            print(f"Ошибка при парсинге KudaGo: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"Парсинг KudaGo завершен. Найдено мест: {len(places)}")
        return places
    
    async def parse_2gis(self, query: str = "рестораны", city: str = "Санкт-Петербург", limit: int = 50) -> List[Dict]:
        """Парсинг 2ГИС"""
        places = []
        
        try:
            print(f"Запуск парсинга 2ГИС для запроса: '{query}' в городе {city}")
            
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                # 2ГИС использует поиск через веб-интерфейс
                search_url = f"https://2gis.ru/spb/search/{query}"
                print(f"Запрос к 2ГИС: {search_url}")
                
                response = await client.get(search_url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "ru-RU,ru;q=0.9"
                })
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Ищем карточки мест в 2ГИС
                    cards = soup.find_all("div", class_=re.compile("card|item|snippet|organization"))
                    
                    for card in cards[:limit]:
                        try:
                            # Название
                            name = ""
                            name_elem = card.find("a", class_=re.compile("title|name|link"))
                            if not name_elem:
                                name_elem = card.find("h2") or card.find("h3") or card.find("span", class_=re.compile("title"))
                            if name_elem:
                                name = name_elem.get_text(strip=True)
                            
                            if not name:
                                continue
                            
                            # Адрес
                            address = ""
                            address_elem = card.find("span", class_=re.compile("address|location"))
                            if not address_elem:
                                address_elem = card.find("div", class_=re.compile("address"))
                            if address_elem:
                                address = address_elem.get_text(strip=True)
                            
                            # Категория
                            category = ""
                            category_elem = card.find("span", class_=re.compile("category|type|rubric"))
                            if category_elem:
                                category = category_elem.get_text(strip=True)
                            
                            places.append({
                                "name": name,
                                "address": address if address else None,
                                "city": city,
                                "categories": [category] if category else [],
                                "description": None,
                                "source": "2gis"
                            })
                            print(f"  Найдено место: {name}")
                        except Exception as e:
                            print(f"Ошибка при парсинге карточки 2ГИС: {e}")
                            continue
                else:
                    print(f"2ГИС вернул статус {response.status_code}")
        except Exception as e:
            print(f"Ошибка при парсинге 2ГИС: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"Парсинг 2ГИС завершен. Найдено мест: {len(places)}")
        return places
    
    async def parse_kudago_with_pagination(self, query: str = "restaurants", city: str = "spb", limit: int = 50) -> List[Dict]:
        """Парсинг KudaGo с пагинацией для получения большего количества мест"""
        places = []
        
        query_to_category = {
            "рестораны": "restaurants",
            "бары": "bar",
            "клубы": "night-club",
            "кафе": "cafe",
            "restaurants": "restaurants",
            "bars": "bar",
            "bar": "bar",
            "clubs": "night-club",
            "night-club": "night-club",
            "cafe": "cafe",
        }
        
        category = query_to_category.get(query.lower(), "restaurants")
        
        try:
            print(f"Запуск парсинга KudaGo с пагинацией для запроса '{query}' (категория: {category}) в городе: {city}")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                page = 1
                page_size = 50
                total_fetched = 0
                
                while total_fetched < limit:
                    url = f"https://kudago.com/public-api/v1.4/places/?location={city}&categories={category}&page_size={page_size}&page={page}"
                    print(f"Запрос к API (страница {page}): {url}")
                    
                    try:
                        response = await client.get(url, headers={
                            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                        })
                        
                        if response.status_code == 200:
                            data = response.json()
                            results = data.get("results", [])
                            
                            if not results:
                                print(f"Нет результатов на странице {page}, завершаем")
                                break
                            
                            print(f"Получено {len(results)} результатов со страницы {page}")
                            
                            for item in results:
                                if total_fetched >= limit:
                                    break
                                
                                try:
                                    name = item.get("title", "")
                                    if not name or not isinstance(name, str):
                                        continue
                                    name = name.strip()
                                    if not name:
                                        continue
                                    
                                    # Преобразуем категории
                                    categories = []
                                    kudago_categories = item.get("categories", [])
                                    if isinstance(kudago_categories, list) and len(kudago_categories) > 0:
                                        for cat in kudago_categories:
                                            try:
                                                if isinstance(cat, dict):
                                                    cat_name = cat.get("name", "")
                                                    if cat_name and isinstance(cat_name, str):
                                                        categories.append(cat_name.lower().strip())
                                                elif isinstance(cat, str):
                                                    categories.append(cat.lower().strip())
                                            except Exception:
                                                continue
                                    
                                    if not categories:
                                        categories = [category]
                                    
                                    # Описание
                                    kudago_desc = item.get("description") or ""
                                    if kudago_desc:
                                        kudago_desc = str(kudago_desc).strip()
                                        if len(kudago_desc) > 500:
                                            kudago_desc = kudago_desc[:500] + "..."
                                    else:
                                        kudago_desc = ""
                                    
                                    # Адрес
                                    address = item.get("address") or ""
                                    if address:
                                        address = str(address).strip()
                                    
                                    # Геокоординаты
                                    geo_point = None
                                    coords = item.get("coords")
                                    if coords and isinstance(coords, dict):
                                        try:
                                            lat = coords.get("lat")
                                            lon = coords.get("lon") or coords.get("lng")
                                            if lat is not None and lon is not None:
                                                try:
                                                    lat_float = float(lat)
                                                    lon_float = float(lon)
                                                    geo_point = {
                                                        "lat": lat_float,
                                                        "lng": lon_float
                                                    }
                                                except (ValueError, TypeError):
                                                    geo_point = None
                                        except Exception:
                                            geo_point = None
                                    
                                    # Теги
                                    tags = []
                                    raw_tags = item.get("tags", [])
                                    if isinstance(raw_tags, list):
                                        for tag in raw_tags:
                                            try:
                                                if isinstance(tag, str):
                                                    tags.append(tag.strip())
                                            except Exception:
                                                continue
                                    
                                    places.append({
                                        "name": name,
                                        "address": address if address else None,
                                        "city": "Санкт-Петербург",
                                        "categories": categories,
                                        "description": kudago_desc if kudago_desc else None,
                                        "geo_point": geo_point,
                                        "tags": tags,
                                        "source": "kudago"
                                    })
                                    total_fetched += 1
                                    if total_fetched % 10 == 0:
                                        print(f"  [{total_fetched}/{limit}] Найдено место: {name}")
                                except Exception as e:
                                    print(f"Ошибка при обработке элемента KudaGo: {e}")
                                    continue
                            
                            # Проверяем, есть ли следующая страница
                            next_url = data.get("next")
                            if not next_url or total_fetched >= limit:
                                break
                            
                            page += 1
                            await asyncio.sleep(1)  # Небольшая задержка между запросами
                        else:
                            print(f"KudaGo API вернул статус {response.status_code} на странице {page}")
                            break
                    except Exception as api_error:
                        print(f"Ошибка при запросе к KudaGo API (страница {page}): {api_error}")
                        break
        except Exception as e:
            print(f"Ошибка при парсинге KudaGo с пагинацией: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"Парсинг KudaGo с пагинацией завершен. Найдено мест: {len(places)}")
        return places
    
    async def parse_web_source(self, source: str = "yandex_maps", query: str = "рестораны", limit: int = 50, city: str = "spb") -> List[Dict]:
        """Парсинг веб-источника"""
        places = []
        
        # Маппинг кодов городов для KudaGo
        city_mapping = {
            "msk": "msk",
            "spb": "spb",
            "nsk": "nsk",
            "ekb": "ekb",
            "kzn": "kzn",
            "nnv": "nn",
            "che": "che",
            "sam": "sam",
            "omsk": "omsk",
            "rnd": "rnd",
            "ufa": "ufa",
            "krasnoyarsk": "krasnoyarsk",
            "voronezh": "voronezh",
            "perm": "perm",
            "volgograd": "volgograd",
            "krasnodar": "krasnodar",
            "saratov": "saratov",
            "tyumen": "tyumen",
            "tolyatti": "tolyatti",
            "izhevsk": "izhevsk",
        }
        
        kudago_city = city_mapping.get(city, city)
        
        if source == "yandex_maps":
            places = await self.parse_yandex_maps_search(query, limit=limit)
        elif source == "afisha" or source == "afisha_ru":
            places = await self.parse_afisha_ru(limit=limit)
        elif source == "kudago":
            # Используем версию с пагинацией для получения большего количества мест
            places = await self.parse_kudago_with_pagination(query=query, limit=limit, city=kudago_city)
        elif source == "zoon" or source == "zoon_ru":
            places = await self.parse_zoon_ru(query=query, limit=limit, city=city)
        elif source == "2gis":
            places = await self.parse_2gis(query=query, limit=limit)
        else:
            print(f"Неизвестный источник: {source}")
        
        return places
    
    async def save_parsed_places(self, places: List[Dict]) -> int:
        """Сохранение распарсенных мест в БД"""
        saved_count = 0
        skipped_count = 0
        error_count = 0
        
        print(f"📦 Начинаем сохранение {len(places)} мест...")
        
        for idx, raw_place in enumerate(places, 1):
            try:
                # Валидация входных данных
                if not isinstance(raw_place, dict):
                    print(f"⚠️  [{idx}/{len(places)}] Пропускаем невалидные данные (не dict): {type(raw_place)}")
                    skipped_count += 1
                    continue
                
                # Нормализация
                place_data = await self.normalize_place_data(raw_place)
                if not place_data:
                    print(f"⚠️  [{idx}/{len(places)}] Пропускаем место без названия: {raw_place.get('name', 'unknown')}")
                    skipped_count += 1
                    continue
                
                # Дополнительная валидация
                if not place_data.name or len(place_data.name.strip()) == 0:
                    print(f"⚠️  [{idx}/{len(places)}] Пропускаем место с пустым названием")
                    skipped_count += 1
                    continue
                
                if not place_data.city or len(place_data.city.strip()) == 0:
                    place_data.city = "Санкт-Петербург"
                
                # Проверка на дубликаты
                try:
                    if await self.check_duplicate(place_data.name, place_data.address):
                        print(f"⏭️  [{idx}/{len(places)}] Пропускаем дубликат: {place_data.name}")
                        skipped_count += 1
                        continue
                except Exception as dup_error:
                    print(f"⚠️  [{idx}/{len(places)}] Ошибка проверки дубликата: {dup_error}, продолжаем...")
                
                # Сохранение
                try:
                    await self.place_service.create_place(place_data)
                    saved_count += 1
                    desc_preview = (place_data.description[:50] + "...") if place_data.description and len(place_data.description) > 50 else (place_data.description or "без описания")
                    print(f"✅ [{idx}/{len(places)}] Сохранено: {place_data.name} | {desc_preview}")
                except Exception as save_error:
                    error_count += 1
                    print(f"❌ [{idx}/{len(places)}] Ошибка при сохранении места {place_data.name}: {save_error}")
                    import traceback
                    traceback.print_exc()
                    continue
                
            except Exception as e:
                error_count += 1
                place_name = raw_place.get('name', 'unknown') if isinstance(raw_place, dict) else 'unknown'
                print(f"❌ [{idx}/{len(places)}] Критическая ошибка при обработке места {place_name}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        print(f"📊 Итого: сохранено {saved_count}, пропущено {skipped_count}, ошибок {error_count}")
        return saved_count
    
    async def parse_and_save(self, sources: List[str] = None, queries: List[str] = None, limit_per_query: int = 50, city: str = "spb") -> Dict[str, int]:
        """Парсинг из нескольких источников и сохранение"""
        if sources is None:
            sources = ["yandex_maps", "kudago", "zoon_ru"]
        
        if queries is None:
            queries = ["рестораны", "бары", "клубы", "кафе"]
        
        results = {}
        
        print(f"\n{'='*60}")
        print(f"🚀 НАЧАЛО ПАРСИНГА")
        print(f"{'='*60}")
        print(f"Источники: {', '.join(sources)}")
        print(f"Запросы: {', '.join(queries)}")
        print(f"Город: {city}")
        print(f"Лимит на запрос: {limit_per_query}")
        print(f"{'='*60}\n")
        
        for source in sources:
            source_count = 0
            for query in queries:
                print(f"\n{'─'*60}")
                print(f"📡 Парсинг {source} по запросу '{query}'...")
                print(f"{'─'*60}")
                places = await self.parse_web_source(source, query, limit=limit_per_query, city=city)
                print(f"📥 Найдено мест: {len(places)}")
                saved = await self.save_parsed_places(places)
                source_count += saved
                print(f"💾 Сохранено {saved} мест из {source} по запросу '{query}'")
            
            results[source] = source_count
        
        print(f"\n{'='*60}")
        print(f"✅ ПАРСИНГ ЗАВЕРШЕН")
        print(f"{'='*60}")
        total = sum(results.values())
        for source, count in results.items():
            print(f"  {source}: {count} мест")
        print(f"  ВСЕГО: {total} мест")
        print(f"{'='*60}\n")
        
        return results
    
    async def parse_telegram_channel(self, channel_username: str, limit: int = 100) -> List[Dict]:
        """
        Парсинг Telegram канала через Telethon
        
        Args:
            channel_username: Username канала (например, "@spb_places" или "spb_places")
            limit: Максимальное количество постов для парсинга
        
        Returns:
            Список словарей с данными о местах
        """
        places = []
        
        # Проверяем наличие API ключей
        if not settings.TELEGRAM_API_ID or not settings.TELEGRAM_API_HASH:
            print(f"⚠️  TELEGRAM_API_ID или TELEGRAM_API_HASH не настроены. Пропускаем парсинг канала {channel_username}")
            return places
        
        # Убираем @ если есть
        channel_username = channel_username.lstrip('@')
        
        # Имя файла сессии (хранится в текущей директории)
        session_name = f"telegram_session_{channel_username}"
        
        try:
            print(f"🔍 Начинаем парсинг Telegram канала: {channel_username}")
            
            # Создаем клиент Telethon
            api_id = int(settings.TELEGRAM_API_ID) if settings.TELEGRAM_API_ID.isdigit() else None
            api_hash = settings.TELEGRAM_API_HASH
            
            if not api_id or not api_hash:
                print(f"❌ Неверные настройки Telegram API")
                return places
            
            client = TelegramClient(session_name, api_id, api_hash)
            
            try:
                # Подключаемся к Telegram
                await client.start()
                
                if not await client.is_user_authorized():
                    print(f"⚠️  Необходима авторизация в Telegram. Запустите скрипт авторизации.")
                    return places
                
                # Получаем канал
                try:
                    entity = await client.get_entity(channel_username)
                except UsernameNotOccupiedError:
                    print(f"❌ Канал {channel_username} не найден")
                    return places
                except ChannelPrivateError:
                    print(f"❌ Канал {channel_username} приватный или недоступен")
                    return places
                except Exception as e:
                    print(f"❌ Ошибка при получении канала {channel_username}: {e}")
                    return places
                
                print(f"✅ Подключено к каналу: {entity.title if hasattr(entity, 'title') else channel_username}")
                
                # Парсим посты из канала
                post_count = 0
                try:
                    async for message in client.iter_messages(entity, limit=limit):
                        try:
                            # Пропускаем служебные сообщения
                            if not isinstance(message, Message) or not message.message:
                                continue
                            
                            # Извлекаем данные из поста
                            place_data = self._extract_place_from_telegram_message(message)
                            if place_data:
                                places.append(place_data)
                                post_count += 1
                                if post_count % 10 == 0:
                                    print(f"  📥 Обработано постов: {post_count}, найдено мест: {len(places)}")
                        
                        except FloodWaitError as e:
                            print(f"⚠️  FloodWait: нужно подождать {e.seconds} секунд")
                            await asyncio.sleep(min(e.seconds, 60))  # Ограничиваем ожидание до 60 секунд
                            continue
                        except Exception as e:
                            print(f"⚠️  Ошибка при обработке поста: {e}")
                            continue
                except Exception as e:
                    print(f"⚠️  Ошибка при итерации по сообщениям: {e}")
                    # Продолжаем работу, даже если была ошибка
                
                print(f"✅ Парсинг канала {channel_username} завершен. Обработано постов: {post_count}, найдено мест: {len(places)}")
                
            finally:
                await client.disconnect()
        
        except Exception as e:
            print(f"❌ Критическая ошибка при парсинге канала {channel_username}: {e}")
            import traceback
            traceback.print_exc()
        
        return places
    
    def _extract_place_from_telegram_message(self, message: Message) -> Optional[Dict]:
        """
        Извлечение данных о месте из сообщения Telegram
        
        Args:
            message: Объект сообщения Telethon
        
        Returns:
            Словарь с данными о месте или None
        """
        if not message.message:
            return None
        
        text = message.message.strip()
        if not text or len(text) < 10:  # Минимальная длина текста
            return None
        
        # Паттерны для извлечения данных
        place_data = {
            "name": None,
            "address": None,
            "description": None,
            "categories": [],
            "city": "Санкт-Петербург",
            "source": "telegram"
        }
        
        # Извлечение названия (обычно в начале поста, может быть в кавычках или на отдельной строке)
        name_patterns = [
            r'^(.+?)(?:\n|$)',  # Первая строка
            r'["«](.+?)["»]',  # В кавычках
            r'^(.+?)(?:\s*[-–—]\s*)',  # До тире
            r'Название[:\s]+(.+?)(?:\n|$)',  # После слова "Название"
            r'Место[:\s]+(.+?)(?:\n|$)',  # После слова "Место"
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
            if match:
                candidate_name = match.group(1).strip()
                # Проверяем, что это похоже на название (не слишком длинное, не адрес)
                if 3 <= len(candidate_name) <= 100 and not self._looks_like_address(candidate_name):
                    place_data["name"] = candidate_name
                    break
        
        # Если название не найдено, берем первую строку
        if not place_data["name"]:
            first_line = text.split('\n')[0].strip()
            if 3 <= len(first_line) <= 100:
                place_data["name"] = first_line
        
        # Извлечение адреса
        address_patterns = [
            r'Адрес[:\s]+(.+?)(?:\n|$)',  # После слова "Адрес"
            r'Адрес[:\s]+(.+?)(?:\n|$)',  # После слова "Адрес"
            r'([А-ЯЁ][а-яё]+(?:\.|,)?\s+(?:просп|пр|ул|улица|пер|переулок|наб|набережная|пл|площадь|ш|шоссе)[\s\S]+?(?:\d+[А-Я]?)?)',  # Стандартный формат адреса
            r'(Санкт-Петербург[,\s]+[А-ЯЁ][а-яё]+(?:\.|,)?\s+(?:просп|пр|ул|улица|пер|переулок|наб|набережная|пл|площадь|ш|шоссе)[\s\S]+?(?:\d+[А-Я]?)?)',  # С городом
            r'([А-ЯЁ][а-яё]+(?:\.|,)?\s+(?:просп|пр|ул|улица|пер|переулок|наб|набережная|пл|площадь|ш|шоссе)[\s\S]+?(?:\d+[А-Я]?)?)',  # Без города
        ]
        
        for pattern in address_patterns:
            match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
            if match:
                candidate_address = match.group(1).strip()
                if 5 <= len(candidate_address) <= 200:
                    place_data["address"] = candidate_address
                    break
        
        # Извлечение категорий из текста
        category_keywords = {
            'ресторан': ['ресторан', 'restaurant'],
            'кафе': ['кафе', 'cafe', 'кофейня', 'кофе'],
            'бар': ['бар', 'bar', 'паб', 'pub', 'пивная'],
            'клуб': ['клуб', 'club', 'ночной клуб', 'nightclub', 'дискотека'],
            'пиццерия': ['пиццерия', 'pizzeria', 'пицца'],
            'суши': ['суши', 'sushi', 'японская кухня'],
            'стейк-хаус': ['стейк', 'steak', 'стейк-хаус'],
            'кальянная': ['кальян', 'hookah', 'кальянная'],
        }
        
        text_lower = text.lower()
        for category, keywords in category_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                if category not in place_data["categories"]:
                    place_data["categories"].append(category)
        
        # Если категорий нет, пытаемся определить по названию
        if not place_data["categories"] and place_data["name"]:
            name_lower = place_data["name"].lower()
            for category, keywords in category_keywords.items():
                if any(keyword in name_lower for keyword in keywords):
                    place_data["categories"].append(category)
                    break
        
        # Описание - весь текст поста или часть после названия/адреса
        description = text
        # Убираем название и адрес из описания, если они найдены
        if place_data["name"]:
            description = description.replace(place_data["name"], "", 1)
        if place_data["address"]:
            description = description.replace(place_data["address"], "", 1)
        
        # Очищаем описание от лишних пробелов
        description = re.sub(r'\s+', ' ', description).strip()
        if len(description) > 500:
            description = description[:500] + "..."
        
        if description and len(description) > 10:
            place_data["description"] = description
        
        # Проверяем, что есть хотя бы название
        if not place_data["name"]:
            return None
        
        # Если нет категорий, ставим "другое"
        if not place_data["categories"]:
            place_data["categories"] = ["другое"]
        
        return place_data
    
    def _looks_like_address(self, text: str) -> bool:
        """Проверка, похож ли текст на адрес"""
        address_indicators = [
            r'\d+',  # Содержит цифры
            r'(?:просп|пр|ул|улица|пер|переулок|наб|набережная|пл|площадь|ш|шоссе)',
            r'Санкт-Петербург',
            r'СПб',
        ]
        
        for pattern in address_indicators:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        
        return False
