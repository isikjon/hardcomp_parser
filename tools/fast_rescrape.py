#!/usr/bin/env python
"""Быстрый допарсинг с прокси"""
import asyncio
import json
import sys
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(line_buffering=True)
sys.path.insert(0, 'scraper')

from regard_scraper.config import ScraperConfig
from regard_scraper.api_client import RegardAPIClient
from regard_scraper.scraper import sanitize_filename
from regard_scraper.logger import show_banner

DATA_DIR = Path(r"C:\Users\webse\Desktop\catalog_data_full")
PROXY_FILE = Path(r"C:\Users\webse\Desktop\hardcomp\proxies_2025-12-01.txt")

CATEGORIES = {
    1540: ("Оргтехника", 22028),
    1163: ("Электроника", 6223),
    1126: ("Накопители_данных", 2340),
    1798: ("Уценённый_товар", 104),
}


def get_existing_ids(folder):
    """Получить ID уже спарсенных товаров"""
    ids = set()
    if not folder.exists():
        return ids
    for f in folder.rglob("*.json"):
        if f.name.startswith("_"):
            continue
        try:
            ids.add(int(f.stem.split("_")[0]))
        except:
            pass
    return ids


async def rescrape(cat_id, folder_name, expected):
    """Допарсить категорию"""
    folder = DATA_DIR / folder_name
    existing_ids = get_existing_ids(folder)
    
    if len(existing_ids) >= expected:
        print(f"✓ {folder_name}: {len(existing_ids)}/{expected}", flush=True)
        return 0
    
    print(f"\n{'='*50}", flush=True)
    print(f"→ {folder_name}", flush=True)
    print(f"  Есть: {len(existing_ids)}, Надо: {expected}", flush=True)
    print(f"{'='*50}", flush=True)
    
    config = ScraperConfig(
        batch_size=100,
        concurrent_requests=50,
        min_delay=0.05,
        max_delay=0.15,
        proxy_file=PROXY_FILE if PROXY_FILE.exists() else None,
    )
    
    folder.mkdir(parents=True, exist_ok=True)
    saved = 0
    
    async with RegardAPIClient(config) as client:
        r = await client.get_products_list(cat_id, 0, 1)
        total = r.get("recordsFiltered", 0)
        print(f"  API total: {total}", flush=True)
        
        start = 0
        while start < total:
            try:
                r = await client.get_products_list(cat_id, start, 100)
                products = r.get("data", [])
                if not products:
                    break
                
                batch_new = 0
                for raw in products:
                    pid = raw.get("id")
                    if pid in existing_ids:
                        continue
                    try:
                        p = client.parse_product(raw)
                        fn = sanitize_filename(f"{p.id}_{p.seo_url or p.title}")
                        fp = folder / f"{fn}.json"
                        with open(fp, "w", encoding="utf-8") as f:
                            json.dump(p.to_dict(), f, ensure_ascii=False, indent=2)
                        existing_ids.add(pid)
                        saved += 1
                        batch_new += 1
                    except:
                        pass
                
                pct = min(100, start * 100 // total) if total else 100
                s = f"+{batch_new}" if batch_new else "skip"
                print(f"  [{pct:>3}%] {start:>5}/{total} | {s} | new={saved}", flush=True)
                start += 100
            except Exception as e:
                print(f"  ERR {start}: {e}", flush=True)
                await asyncio.sleep(1)
                start += 100
    
    print(f"✓ {folder_name}: добавлено {saved}", flush=True)
    return saved


async def main():
    show_banner()
    print("\n" + "="*50, flush=True)
    print("🚀 FAST RESCRAPE WITH PROXIES", flush=True)
    print("="*50, flush=True)
    print(f"Proxies: {'✓' if PROXY_FILE.exists() else '✗'}", flush=True)
    
    t0 = datetime.now()
    total = 0
    for cid, (name, exp) in CATEGORIES.items():
        total += await rescrape(cid, name, exp)
    
    elapsed = (datetime.now() - t0).total_seconds()
    print(f"\n{'='*50}", flush=True)
    print(f"✅ ИТОГО: +{total} товаров за {elapsed:.0f} сек", flush=True)
    print(f"{'='*50}\n", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
