"""Асинхронный API клиент для Regard.ru"""

import asyncio
import random
import json
from typing import Optional, Any
from datetime import datetime
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from regard_scraper.config import ScraperConfig, ProxyConfig
from regard_scraper.models import CategoryInfo, Product, ProductBadge, ProductSpecification
from regard_scraper.logger import log


class RegardAPIClient:
    """Асинхронный клиент для API Regard.ru"""
    
    def __init__(self, config: ScraperConfig):
        self.config = config
        self.proxies: list[dict] = []
        self.proxy_index = 0
        self.request_count = 0
        
        if config.proxy_file:
            proxy_config = ProxyConfig(file_path=config.proxy_file)
            self.proxies = proxy_config.load_proxies()
            if self.proxies:
                log.info(f"[green]✓[/green] Загружено [bold]{len(self.proxies)}[/bold] прокси")
        
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
    
    async def start(self):
        """Инициализация HTTP клиента"""
        timeout = httpx.Timeout(30.0, connect=10.0)
        limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
        
        self._client = httpx.AsyncClient(
            timeout=timeout,
            limits=limits,
            http2=True,
            follow_redirects=True,
        )
        log.info("[green]✓[/green] HTTP клиент инициализирован")
    
    async def close(self):
        """Закрытие клиента"""
        if self._client:
            await self._client.aclose()
            log.info("[green]✓[/green] HTTP клиент закрыт")
    
    def _get_proxy(self) -> Optional[str]:
        """Получить текущий прокси"""
        if not self.proxies:
            return None
        
        proxy = self.proxies[self.proxy_index]
        
        # Ротация прокси
        self.request_count += 1
        if self.request_count >= self.config.concurrent_requests * 2:
            self.request_count = 0
            self.proxy_index = (self.proxy_index + 1) % len(self.proxies)
        
        return proxy.get('http')
    
    def _get_headers(self) -> dict:
        """Получить заголовки с рандомным User-Agent"""
        return self.config.get_headers()
    
    async def _delay(self):
        """Случайная задержка между запросами"""
        delay = random.uniform(self.config.min_delay, self.config.max_delay)
        await asyncio.sleep(delay)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
    )
    async def _request(
        self, 
        method: str, 
        endpoint: str, 
        data: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Optional[dict]:
        """Выполнить HTTP запрос с retry"""
        url = f"{self.config.api_base}{endpoint}"
        headers = self._get_headers()
        proxy = self._get_proxy()
        
        try:
            if method.upper() == "POST":
                response = await self._client.post(
                    url, 
                    json=data, 
                    headers=headers,
                    # proxies=proxy  # Uncomment if proxy needed
                )
            else:
                response = await self._client.get(
                    url, 
                    params=params, 
                    headers=headers,
                    # proxies=proxy
                )
            
            # Проверяем статус
            if response.status_code >= 400:
                log.warning(f"[yellow]⚠[/yellow] HTTP {response.status_code}: {endpoint}")
                return None
            
            return response.json()
            
        except httpx.HTTPStatusError as e:
            log.warning(f"[yellow]⚠[/yellow] HTTP {e.response.status_code}: {endpoint}")
            return None
        except Exception as e:
            log.error(f"[red]✗[/red] Ошибка запроса {endpoint}: {e}")
            raise
        finally:
            await self._delay()
    
    # ==================== API МЕТОДЫ ====================
    
    async def get_catalog_categories(self) -> list[dict]:
        """Получить все категории каталога"""
        log.info("[cyan]→[/cyan] Загрузка категорий каталога...")
        
        response = await self._request("POST", "/catalog/mobile")
        if not response:
            return []
        
        categories = response.get("categories", [])
        log.info(f"[green]✓[/green] Получено [bold]{len(categories)}[/bold] популярных категорий")
        return categories
    
    async def get_root_categories(self) -> list[dict]:
        """Получить ВСЕ корневые категории каталога"""
        log.info("[cyan]→[/cyan] Загрузка всех корневых категорий...")
        
        # ПРАВИЛЬНЫЕ корневые категории из каталога regard.ru
        # Получены из парсинга HTML страницы /catalog/all (03.12.2025)
        root_category_ids = [
            1536,       # Комплектующие для ПК (~9,674)
            1026,       # Периферия (~6,071)  
            1053,       # Сетевое оборудование (~14,364)
            1540,       # Оргтехника (~22,027)
            1126,       # Накопители данных (~2,288)
            1537,       # Компьютеры и ноутбуки (~2,729)
            1270,       # Кабели и переходники (~5,165)
            1133,       # Серверное оборудование (~2,651)
            1163,       # Электроника (~6,223)
            1480,       # Средства связи (~1,418)
            1339,       # Бытовая техника (~6,736)
            1489,       # Инструменты и электротовары (~9,560)
            402034,     # Игровые приставки, настольные игры, сувениры (~2,390)
            1798,       # Уценённый товар (~104)
            34873502,   # Канцтовары (~908)
        ]
        
        root_categories = []
        
        for cat_id in root_category_ids:
            try:
                cat_info = await self.get_category_info(cat_id)
                if cat_info:
                    root_categories.append({
                        "id": cat_id,
                        "title": cat_info.get("title", ""),
                        "full_title": cat_info.get("full_title", ""),
                        "seo_url": cat_info.get("seo_url", ""),
                        "goods_count": cat_info.get("goods_count", 0),
                        "subcategories": cat_info.get("subcategories", []),
                    })
                    log.info(f"  [dim]├─[/dim] {cat_info.get('title', cat_id)}: {cat_info.get('goods_count', 0)} товаров")
            except Exception as e:
                log.debug(f"Не удалось получить категорию {cat_id}: {e}")
        
        log.info(f"[green]✓[/green] Загружено [bold]{len(root_categories)}[/bold] корневых категорий")
        return root_categories
    
    async def get_category_info(self, category_id: int) -> Optional[dict]:
        """Получить информацию о категории"""
        try:
            response = await self._request("GET", f"/categories/{category_id}")
            return response
        except Exception as e:
            log.debug(f"Ошибка получения категории {category_id}: {e}")
            return None
    
    async def get_products_list(
        self, 
        category_id: Optional[int] = None,
        start: int = 0,
        length: int = 100,
        product_ids: Optional[list[int]] = None,
    ) -> dict:
        """Получить список товаров"""
        scope = {}
        
        if product_ids:
            scope["byIds"] = product_ids
            scope["showHidden"] = True
        elif category_id:
            scope["byCategory"] = category_id
        
        data = {
            "start": start,
            "length": length,
            "scope": scope,
        }
        
        try:
            response = await self._request("POST", "/goods/list", data=data)
            if not response:
                return {"data": [], "recordsFiltered": 0}
            return response
        except Exception as e:
            log.warning(f"[yellow]⚠[/yellow] Ошибка получения товаров: {e}")
            return {"data": [], "recordsFiltered": 0}
    
    async def get_all_products_in_category(
        self, 
        category_id: int,
        on_batch: Optional[callable] = None,
    ) -> list[dict]:
        """Получить все товары в категории с пагинацией"""
        all_products = []
        start = 0
        batch_size = self.config.batch_size
        
        try:
            # Первый запрос для получения общего количества
            first_batch = await self.get_products_list(
                category_id=category_id, 
                start=0, 
                length=batch_size
            )
            
            total = first_batch.get("recordsFiltered", 0)
            products = first_batch.get("data", [])
            all_products.extend(products)
            
            if on_batch and products:
                on_batch(len(products), len(all_products), total)
            
            if total <= batch_size or not products:
                return all_products
            
            # Остальные страницы
            start = batch_size
            while start < total:
                batch = await self.get_products_list(
                    category_id=category_id, 
                    start=start, 
                    length=batch_size
                )
                products = batch.get("data", [])
                if not products:
                    break
                
                all_products.extend(products)
                
                if on_batch:
                    on_batch(len(products), len(all_products), total)
                
                start += batch_size
                
        except Exception as e:
            log.warning(f"[yellow]⚠[/yellow] Ошибка загрузки товаров категории {category_id}: {e}")
        
        return all_products
    
    async def get_product_details(self, product_id: int) -> Optional[dict]:
        """Получить детальную информацию о товаре"""
        # API возвращает полные данные в goods/list
        response = await self.get_products_list(product_ids=[product_id])
        products = response.get("data", [])
        return products[0] if products else None
    
    async def get_product_characteristics(self, product_id: int) -> list[dict]:
        """Получить характеристики товара"""
        response = await self._request("GET", f"/goods/{product_id}/characteristics")
        if not response:
            return []
        return response.get("data", [])
    
    # ==================== ПАРСИНГ ДАННЫХ ====================
    
    def parse_product(self, data: dict) -> Product:
        """Парсинг данных товара в модель Product"""
        # Фото
        photos = []
        if data.get("photos") and data["photos"].get("urls"):
            base_url = "https://www.regard.ru/api/site/cacheimg/goods"
            for url in data["photos"]["urls"]:
                if url.startswith("/"):
                    photos.append(f"{base_url}{url}/800")
                else:
                    photos.append(url)
        
        main_photo = photos[0] if photos else None
        if data.get("photo"):
            photo_url = data["photo"]
            if photo_url.startswith("/"):
                main_photo = f"https://www.regard.ru/api/site/cacheimg/goods{photo_url}/800"
        
        # Бейджи
        badges = []
        for badge_data in data.get("badges", []):
            badges.append(ProductBadge(
                text=badge_data.get("text", ""),
                type=badge_data.get("type", ""),
                background_color=badge_data.get("background_color"),
                text_color=badge_data.get("text_color"),
            ))
        
        # URL товара
        seo_url = data.get("seo_url", "")
        product_url = f"https://www.regard.ru/product/{data['id']}/{seo_url}" if seo_url else None
        
        # Группа/категория
        group_info = data.get("group", {})
        category_name = None
        if group_info and group_info.get("parentsNames"):
            category_name = " / ".join(group_info.get("parentsNames", []))
        
        return Product(
            id=data["id"],
            title=data.get("title", ""),
            full_title=data.get("full_title"),
            vendor=data.get("vendor"),
            vendor_id=data.get("vendor_id"),
            vendor_code=data.get("vendorcode"),
            vendor_url=data.get("vendor_url"),
            
            price=data.get("price", 0),
            price_old=data.get("price_old"),
            discounted_price=data.get("discounted_price"),
            bonus=data.get("bonus", 0),
            
            category_id=data.get("category_id_char"),
            category_name=category_name,
            group_id=data.get("grpid"),
            group_name=group_info.get("name") if group_info else None,
            
            photos=photos,
            main_photo=main_photo,
            
            brief=data.get("brief"),
            description=data.get("postscript"),
            
            width=data.get("width"),
            height=data.get("height"),
            depth=data.get("depth"),
            mass=data.get("mass"),
            
            reviews_count=data.get("reviews_count", 0),
            reviews_stars=data.get("reviews_stars", 0.0),
            popularity=data.get("popular", 0),
            
            in_stock=data.get("show_flag", 1) == 1,
            preorder=data.get("preorder", 0) == 1,
            max_delivery_days=data.get("max_day", 1),
            
            badges=badges,
            
            seo_url=seo_url,
            alternative_pn=data.get("alternative_pn") or [],
            
            modifications=data.get("modifications", {}),
            
            url=product_url,
        )
    
    def parse_category(self, data: dict) -> CategoryInfo:
        """Парсинг категории"""
        photo_url = None
        if data.get("photo") and len(data["photo"]) > 0:
            photo_url = f"https://www.regard.ru/api/site{data['photo'][0].get('src', '')}"
        
        return CategoryInfo(
            id=data["id"],
            title=data.get("title", ""),
            full_title=data.get("full_title"),
            parent_id=data.get("parent_id"),
            seo_url=data.get("seo_url"),
            popularity=data.get("popularity", 0),
            goods_count=data.get("goods_count", 0),
            photo_url=photo_url,
        )

