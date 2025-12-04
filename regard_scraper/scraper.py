"""Главный модуль парсинга Regard.ru"""

import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable, Any
from collections import defaultdict

from regard_scraper.config import ScraperConfig
from regard_scraper.models import CategoryInfo, Product, ScrapingStats
from regard_scraper.api_client import RegardAPIClient
from regard_scraper.logger import (
    log, console, create_progress, 
    show_banner, show_config_panel, show_stats_panel,
    show_category_tree, format_time, format_number, LiveStats
)


def sanitize_filename(name: str) -> str:
    """Преобразование имени в безопасное имя файла"""
    # Заменяем недопустимые символы
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', '_', name)
    name = name.strip('._')
    return name[:100]  # Ограничение длины


class RegardScraper:
    """Главный класс парсера Regard.ru"""
    
    def __init__(self, config: Optional[ScraperConfig] = None):
        self.config = config or ScraperConfig()
        self.stats = ScrapingStats()
        self.categories: dict[int, dict] = {}
        self.category_tree: list[dict] = []
        
    async def initialize(self):
        """Инициализация парсера"""
        show_banner()
        
        # Создаём директории
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        
        show_config_panel({
            "📁 Выходная папка": str(self.config.output_dir),
            "🌐 Параллельных запросов": self.config.concurrent_requests,
            "📦 Размер пакета": self.config.batch_size,
            "🔄 Прокси файл": str(self.config.proxy_file) if self.config.proxy_file else "Нет",
            "⏱️ Задержка": f"{self.config.min_delay}-{self.config.max_delay} сек",
        })
    
    async def fetch_all_categories(self, client: RegardAPIClient) -> dict[int, dict]:
        """Получить ВСЕ категории с подкатегориями рекурсивно"""
        log.info("\n[bold cyan]━━━ ЭТАП 1: Загрузка ВСЕХ категорий ━━━[/bold cyan]\n")
        
        categories = {}
        
        # Получаем ВСЕ корневые категории
        root_cats = await client.get_root_categories()
        
        async def process_category_recursive(cat_data: dict, parent_id: Optional[int] = None, depth: int = 0):
            """Рекурсивно обрабатываем категорию и её подкатегории"""
            cat_id = cat_data.get("id")
            if not cat_id or cat_id in categories:
                return
            
            # Добавляем категорию
            categories[cat_id] = {
                "id": cat_id,
                "title": cat_data.get("title", ""),
                "full_title": cat_data.get("full_title", ""),
                "parent_id": parent_id,
                "seo_url": cat_data.get("seo_url", ""),
                "goods_count": cat_data.get("goods_count", 0),
                "children": [],
                "depth": depth,
            }
            
            # Получаем подкатегории
            subcats = cat_data.get("subcategories", [])
            
            # Если нет подкатегорий в данных, пробуем получить через API
            if not subcats and depth < 5:  # Ограничение глубины
                try:
                    cat_info = await client.get_category_info(cat_id)
                    if cat_info:
                        subcats = cat_info.get("subcategories", [])
                        # Обновляем количество товаров
                        if cat_info.get("goods_count"):
                            categories[cat_id]["goods_count"] = cat_info["goods_count"]
                except Exception:
                    pass
            
            # Рекурсивно обрабатываем подкатегории
            for subcat in subcats:
                sub_id = subcat.get("id")
                if sub_id and sub_id not in categories:
                    categories[cat_id]["children"].append(sub_id)
                    await process_category_recursive(subcat, cat_id, depth + 1)
        
        # Обрабатываем все корневые категории
        log.info("[cyan]→[/cyan] Рекурсивная загрузка подкатегорий...")
        
        for root_cat in root_cats:
            await process_category_recursive(root_cat, None, 0)
        
        # Считаем статистику
        root_count = sum(1 for c in categories.values() if c.get("parent_id") is None)
        leaf_count = sum(1 for c in categories.values() if not c.get("children"))
        total_products = sum(c.get("goods_count", 0) for c in categories.values() if not c.get("children"))
        
        log.info(f"\n[green]✓[/green] Загружено категорий:")
        log.info(f"    [cyan]├─[/cyan] Корневых: [bold]{root_count}[/bold]")
        log.info(f"    [cyan]├─[/cyan] Всего: [bold]{len(categories)}[/bold]")
        log.info(f"    [cyan]├─[/cyan] Конечных (для парсинга): [bold]{leaf_count}[/bold]")
        log.info(f"    [cyan]└─[/cyan] Ожидаемо товаров: [bold]{total_products:,}[/bold]")
        
        # Сохраняем структуру категорий
        categories_file = self.config.output_dir / "categories.json"
        with open(categories_file, "w", encoding="utf-8") as f:
            json.dump(categories, f, ensure_ascii=False, indent=2)
        log.info(f"\n[green]✓[/green] Категории сохранены: {categories_file}")
        
        return categories
    
    async def scrape_category_realtime(
        self, 
        client: RegardAPIClient, 
        category_id: int,
        category_info: dict,
        category_dir: Path,
        progress_callback: Optional[Callable] = None,
    ) -> int:
        """Парсинг товаров категории с МГНОВЕННЫМ сохранением каждого товара"""
        category_name = category_info.get("title", f"category_{category_id}")
        
        log.info(f"\n[bold cyan]━━━ {category_name} ━━━[/bold cyan]")
        
        # Создаём папку категории
        category_dir.mkdir(parents=True, exist_ok=True)
        
        # Сохраняем метаданные категории
        meta_file = category_dir / "_category_info.json"
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump({
                "id": category_id,
                "title": category_name,
                "full_title": category_info.get("full_title"),
                "seo_url": category_info.get("seo_url"),
                "started_at": datetime.now().isoformat(),
            }, f, ensure_ascii=False, indent=2)
        
        saved_count = 0
        batch_num = 0
        start = 0
        batch_size = self.config.batch_size
        
        try:
            # Первый запрос - узнаём сколько всего товаров
            first_response = await client.get_products_list(
                category_id=category_id, 
                start=0, 
                length=batch_size
            )
            
            total = first_response.get("recordsFiltered", 0)
            log.info(f"[cyan]📦[/cyan] Всего товаров в категории: [bold]{total}[/bold]")
            log.info(f"[cyan]📁[/cyan] Папка: [dim]{category_dir}[/dim]")
            
            if total == 0:
                log.warning(f"[yellow]⚠[/yellow] Категория пустая")
                return 0
            
            # Обрабатываем первый батч
            products_data = first_response.get("data", [])
            for raw in products_data:
                saved = await self._save_product_realtime(raw, client, category_dir, category_name)
                if saved:
                    saved_count += 1
                    if progress_callback:
                        progress_callback(1, saved_count, total)
            
            batch_num += 1
            log.info(f"[green]✓[/green] Батч {batch_num}: сохранено {len(products_data)} товаров")
            
            # Остальные батчи
            start = batch_size
            while start < total:
                response = await client.get_products_list(
                    category_id=category_id, 
                    start=start, 
                    length=batch_size
                )
                
                products_data = response.get("data", [])
                if not products_data:
                    break
                
                for raw in products_data:
                    saved = await self._save_product_realtime(raw, client, category_dir, category_name)
                    if saved:
                        saved_count += 1
                        if progress_callback:
                            progress_callback(1, saved_count, total)
                
                batch_num += 1
                log.info(f"[green]✓[/green] Батч {batch_num}: +{len(products_data)} | Всего: {saved_count}/{total}")
                
                start += batch_size
            
            # Обновляем метаданные категории
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump({
                    "id": category_id,
                    "title": category_name,
                    "full_title": category_info.get("full_title"),
                    "seo_url": category_info.get("seo_url"),
                    "total_products": saved_count,
                    "started_at": category_info.get("started_at"),
                    "finished_at": datetime.now().isoformat(),
                }, f, ensure_ascii=False, indent=2)
            
            log.info(f"[bold green]✓ {category_name}: {saved_count} товаров сохранено[/bold green]")
            
        except Exception as e:
            log.error(f"[red]✗[/red] Ошибка категории {category_id}: {e}")
            self.stats.errors.append(f"{category_name}: {str(e)}")
        
        return saved_count
    
    async def _save_product_realtime(
        self, 
        raw_data: dict, 
        client: RegardAPIClient, 
        category_dir: Path,
        category_name: str,
    ) -> bool:
        """Мгновенное сохранение одного товара"""
        try:
            product = client.parse_product(raw_data)
            
            # Формируем имя файла
            product_filename = sanitize_filename(f"{product.id}_{product.seo_url or product.title}")
            product_file = category_dir / f"{product_filename}.json"
            
            # Сохраняем
            with open(product_file, "w", encoding="utf-8") as f:
                json.dump(product.to_dict(), f, ensure_ascii=False, indent=2)
            
            # Детальный лог
            price_str = f"{product.price:,}₽" if product.price else "N/A"
            title_short = product.title[:45] + "..." if len(product.title) > 45 else product.title
            
            log.info(f"  [green]💾[/green] {product.id:>7} │ {title_short:<50} │ {price_str:>12} │ [dim]{product_filename}.json[/dim]")
            
            return True
            
        except Exception as e:
            product_id = raw_data.get("id", "?")
            log.warning(f"  [red]✗[/red] Ошибка товара {product_id}: {e}")
            self.stats.failed_products += 1
            return False
    
    
    def get_leaf_categories(self, categories: dict[int, dict]) -> list[dict]:
        """Получить конечные категории (без подкатегорий)"""
        leaf_cats = []
        for cat_id, cat_info in categories.items():
            if not cat_info.get("children") or len(cat_info["children"]) == 0:
                if cat_info.get("goods_count", 0) > 0:
                    leaf_cats.append(cat_info)
        return sorted(leaf_cats, key=lambda x: x.get("goods_count", 0), reverse=True)
    
    def build_category_path(self, categories: dict[int, dict], category_id: int) -> Path:
        """Построить путь к категории на основе иерархии"""
        path_parts = []
        current_id = category_id
        
        while current_id:
            cat = categories.get(current_id)
            if not cat:
                break
            path_parts.insert(0, sanitize_filename(cat.get("title", str(current_id))))
            current_id = cat.get("parent_id")
        
        return Path(*path_parts) if path_parts else Path(str(category_id))
    
    async def run(self, limit_categories: Optional[int] = None):
        """Запуск полного парсинга с РЕАЛТАЙМ сохранением"""
        self.stats.start_time = datetime.now()
        
        await self.initialize()
        
        async with RegardAPIClient(self.config) as client:
            # Этап 1: Получение категорий
            categories = await self.fetch_all_categories(client)
            self.categories = categories
            
            # Получаем конечные категории для парсинга
            leaf_categories = self.get_leaf_categories(categories)
            
            if limit_categories:
                leaf_categories = leaf_categories[:limit_categories]
            
            self.stats.total_categories = len(leaf_categories)
            
            # Считаем общее количество товаров
            total_products = sum(cat.get("goods_count", 0) for cat in leaf_categories)
            self.stats.total_products = total_products
            
            log.info(f"\n[bold cyan]━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━[/bold cyan]")
            log.info(f"[bold cyan]  ЭТАП 2: ПАРСИНГ ТОВАРОВ (REALTIME MODE)  [/bold cyan]")
            log.info(f"[bold cyan]━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━[/bold cyan]")
            log.info(f"[cyan]📁[/cyan] Категорий: [bold]{len(leaf_categories)}[/bold]")
            log.info(f"[cyan]📦[/cyan] Товаров ожидается: [bold]{total_products:,}[/bold]")
            log.info(f"[cyan]💾[/cyan] Режим: [bold green]REALTIME SAVE[/bold green] (каждый товар сохраняется мгновенно)")
            log.info(f"[cyan]📂[/cyan] Папка: [bold]{self.config.output_dir}[/bold]\n")
            
            for idx, cat_info in enumerate(leaf_categories, 1):
                cat_id = cat_info["id"]
                cat_name = cat_info.get("title", str(cat_id))
                
                log.info(f"\n[bold white]{'='*60}[/bold white]")
                log.info(f"[bold white]  [{idx}/{len(leaf_categories)}] {cat_name}[/bold white]")
                log.info(f"[bold white]{'='*60}[/bold white]")
                
                # Строим путь к категории
                cat_path = self.build_category_path(categories, cat_id)
                full_path = self.config.output_dir / cat_path
                
                # Парсим с мгновенным сохранением
                saved_count = await self.scrape_category_realtime(
                    client, 
                    cat_id, 
                    cat_info,
                    category_dir=full_path,
                )
                
                self.stats.scraped_products += saved_count
                self.stats.scraped_categories += 1
                
                # Промежуточная статистика
                elapsed = (datetime.now() - self.stats.start_time).total_seconds()
                rate = self.stats.scraped_products / elapsed if elapsed > 0 else 0
                log.info(f"[dim]📊 Прогресс: {self.stats.scraped_products:,}/{total_products:,} товаров | {rate:.1f}/сек | {format_time(elapsed)}[/dim]")
        
        self.stats.end_time = datetime.now()
        
        # Показываем итоговую статистику
        self._show_final_stats()
    
    async def run_single_category(self, category_id: int):
        """Парсинг одной категории"""
        self.stats.start_time = datetime.now()
        
        await self.initialize()
        
        async with RegardAPIClient(self.config) as client:
            # Получаем информацию о категории
            cat_info = await client.get_category_info(category_id)
            if not cat_info:
                log.error(f"[red]✗[/red] Категория {category_id} не найдена")
                return
            
            log.info(f"\n[bold cyan]━━━ Парсинг категории: {cat_info.get('title')} ━━━[/bold cyan]\n")
            
            # Парсим товары
            products = await self.scrape_category(client, category_id, cat_info)
            
            if products:
                # Сохраняем
                await self.save_category_products(cat_info, products)
                self.stats.scraped_products = len(products)
            
            self.stats.scraped_categories = 1
        
        self.stats.end_time = datetime.now()
        self._show_final_stats()
    
    async def run_products_by_ids(self, product_ids: list[int]):
        """Парсинг товаров по списку ID"""
        self.stats.start_time = datetime.now()
        
        await self.initialize()
        
        async with RegardAPIClient(self.config) as client:
            log.info(f"\n[bold cyan]━━━ Парсинг {len(product_ids)} товаров ━━━[/bold cyan]\n")
            
            products = []
            
            with create_progress() as progress:
                task = progress.add_task("[cyan]Загрузка товаров...", total=len(product_ids))
                
                # Разбиваем на пакеты
                batch_size = self.config.batch_size
                for i in range(0, len(product_ids), batch_size):
                    batch_ids = product_ids[i:i + batch_size]
                    
                    response = await client.get_products_list(product_ids=batch_ids)
                    batch_products = response.get("data", [])
                    
                    for raw in batch_products:
                        try:
                            product = client.parse_product(raw)
                            products.append(product)
                        except Exception as e:
                            log.warning(f"[yellow]⚠[/yellow] Ошибка парсинга: {e}")
                    
                    progress.update(task, advance=len(batch_ids))
            
            # Сохраняем
            output_dir = self.config.output_dir / "custom_products"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            for product in products:
                product_file = output_dir / f"{product.id}.json"
                with open(product_file, "w", encoding="utf-8") as f:
                    json.dump(product.to_dict(), f, ensure_ascii=False, indent=2)
            
            self.stats.scraped_products = len(products)
            log.info(f"[green]✓[/green] Сохранено: {output_dir} ({len(products)} товаров)")
        
        self.stats.end_time = datetime.now()
        self._show_final_stats()
    
    def _show_final_stats(self):
        """Показать итоговую статистику"""
        console.print("\n")
        
        show_stats_panel({
            "📁 Категорий обработано": f"{self.stats.scraped_categories}/{self.stats.total_categories}",
            "📦 Товаров спарсено": format_number(self.stats.scraped_products),
            "❌ Ошибок": self.stats.failed_products,
            "⏱️ Время выполнения": format_time(self.stats.duration_seconds),
            "⚡ Скорость": f"{self.stats.products_per_second:.1f} товаров/сек",
            "💾 Выходная папка": str(self.config.output_dir),
        })
        
        if self.stats.errors:
            log.warning(f"\n[yellow]⚠ Ошибки ({len(self.stats.errors)}):[/yellow]")
            for error in self.stats.errors[:10]:
                log.warning(f"  • {error}")
            if len(self.stats.errors) > 10:
                log.warning(f"  ... и ещё {len(self.stats.errors) - 10}")

