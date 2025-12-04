#!/usr/bin/env python
"""Проверка подкатегорий"""

import asyncio
import sys
sys.path.insert(0, 'scraper')

from regard_scraper.config import ScraperConfig
from regard_scraper.api_client import RegardAPIClient


async def check_category(cat_id: int, name: str):
    config = ScraperConfig()
    async with RegardAPIClient(config) as client:
        cat = await client.get_category_info(cat_id)
        if cat:
            print(f"\n{'='*70}")
            print(f"Категория: {cat.get('title')}")
            print(f"ID: {cat_id}")
            print(f"Товаров всего: {cat.get('goods_count', 0)}")
            
            subs = cat.get('subcategories', [])
            print(f"Подкатегорий: {len(subs)}")
            print("-"*70)
            
            total = 0
            for s in subs[:30]:  # Первые 30
                cnt = s.get('goods_count', 0)
                total += cnt
                title = s.get('title', '')[:35]
                print(f"  {s.get('id'):>6} | {title:<35} | {cnt:>5}")
            
            if len(subs) > 30:
                print(f"  ... и ещё {len(subs) - 30} подкатегорий")
                for s in subs[30:]:
                    total += s.get('goods_count', 0)
            
            print("-"*70)
            print(f"Итого в подкатегориях: {total}")
            
            # Проверяем сколько товаров даёт goods/list для корневой категории
            response = await client.get_products_list(category_id=cat_id, start=0, length=1)
            api_total = response.get('recordsFiltered', 0)
            print(f"API recordsFiltered: {api_total}")
            

async def main():
    # Проблемные категории
    categories = [
        (1536, "Комплектующие для ПК"),
        (1540, "Оргтехника"),
        (1163, "Электроника"),
        (1126, "Накопители данных"),
        (1798, "Уценённый товар"),
    ]
    
    for cat_id, name in categories:
        await check_category(cat_id, name)


if __name__ == "__main__":
    asyncio.run(main())

