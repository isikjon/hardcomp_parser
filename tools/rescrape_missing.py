#!/usr/bin/env python
"""Допарсинг недостающих товаров"""

import asyncio
import json
import sys
from pathlib import Path
from datetime import datetime

# Отключаем буферизацию вывода
sys.stdout.reconfigure(line_buffering=True)
sys.path.insert(0, 'scraper')

from regard_scraper.config import ScraperConfig
from regard_scraper.api_client import RegardAPIClient
from regard_scraper.scraper import RegardScraper, sanitize_filename
from regard_scraper.logger import log, show_banner


# Путь к данным
DATA_DIR = Path(r"C:\Users\webse\Desktop\catalog_data_full")

# Категории для допарсинга
CATEGORIES_TO_RESCRAPE = {
    1536: ("Комплектующие_для_ПК", 9672),
    1540: ("Оргтехника", 22028),
    1163: ("Электроника", 6223),
    1126: ("Накопители_данных", 2340),
    1798: ("Уценённый_товар", 104),
}


def count_existing(folder: Path) -> int:
    """Подсчёт существующих JSON файлов"""
    if not folder.exists():
        return 0
    return len([f for f in folder.rglob("*.json") if not f.name.startswith("_")])


def get_existing_ids(folder: Path) -> set:
    """Получить ID уже спарсенных товаров"""
    ids = set()
    if not folder.exists():
        return ids
    
    for f in folder.rglob("*.json"):
        if f.name.startswith("_"):
            continue
        # Имя файла: ID_seo-url.json
        try:
            product_id = int(f.stem.split("_")[0])
            ids.add(product_id)
        except:
            pass
    
    return ids


async def rescrape_category(cat_id: int, folder_name: str, expected_count: int):
    """Допарсить недостающие товары в категории"""
    folder = DATA_DIR / folder_name
    existing_count = count_existing(folder)
    
    if existing_count >= expected_count:
        log.info(f"[green]✓[/green] {folder_name}: уже спарсено {existing_count}/{expected_count}")
        return 0
    
    missing = expected_count - existing_count
    log.info(f"\n[yellow]→[/yellow] {folder_name}: спарсено {existing_count}, недостаёт {missing}")
    
    # Получаем ID уже спарсенных товаров
    existing_ids = get_existing_ids(folder)
    log.info(f"  Уже есть ID: {len(existing_ids)}")
    
    config = ScraperConfig(batch_size=100)
    saved_count = 0
    
    async with RegardAPIClient(config) as client:
        # Получаем все товары из категории
        start = 0
        batch_size = 100
        
        # Сначала узнаём общее количество
        first_response = await client.get_products_list(
            category_id=cat_id, 
            start=0, 
            length=1
        )
        total = first_response.get("recordsFiltered", 0)
        log.info(f"  API total: {total}")
        
        folder.mkdir(parents=True, exist_ok=True)
        
        while start < total:
            response = await client.get_products_list(
                category_id=cat_id,
                start=start,
                length=batch_size
            )
            
            products = response.get("data", [])
            if not products:
                break
            
            batch_saved = 0
            for raw in products:
                product_id = raw.get("id")
                
                # Пропускаем если уже есть
                if product_id in existing_ids:
                    continue
                
                # Парсим и сохраняем
                try:
                    product = client.parse_product(raw)
                    
                    filename = sanitize_filename(f"{product.id}_{product.seo_url or product.title}")
                    filepath = folder / f"{filename}.json"
                    
                    with open(filepath, "w", encoding="utf-8") as f:
                        json.dump(product.to_dict(), f, ensure_ascii=False, indent=2)
                    
                    existing_ids.add(product_id)
                    saved_count += 1
                    batch_saved += 1
                    
                    # Логируем каждый 20-й товар
                    if saved_count % 20 == 0:
                        print(f"    💾 +{saved_count}: {product.id} | {product.title[:40]}...", flush=True)
                    
                except Exception as e:
                    print(f"  ⚠ Ошибка товара {product_id}: {e}", flush=True)
            
            start += batch_size
            
            # Всегда показываем прогресс
            pct = start * 100 // total if total > 0 else 100
            print(f"  📦 [{pct:>3}%] {start:>6}/{total} | Новых: {saved_count}", flush=True)
    
    log.info(f"[green]✓[/green] {folder_name}: добавлено {saved_count} новых товаров")
    return saved_count


async def main():
    show_banner()
    
    print("\n" + "="*60)
    print("🔄 ДОПАРСИНГ НЕДОСТАЮЩИХ ТОВАРОВ")
    print("="*60 + "\n")
    
    total_added = 0
    
    for cat_id, (folder_name, expected) in CATEGORIES_TO_RESCRAPE.items():
        added = await rescrape_category(cat_id, folder_name, expected)
        total_added += added
    
    print("\n" + "="*60)
    print(f"✅ ИТОГО ДОБАВЛЕНО: {total_added} товаров")
    print("="*60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())

