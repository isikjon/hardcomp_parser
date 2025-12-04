import re
import json
import time
import random
import logging
import os
from pathlib import Path
from datetime import datetime
from typing import Optional
from playwright.sync_api import sync_playwright, Page
from selectolax.parser import HTMLParser
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn
from rich.logging import RichHandler

from store77_scraper.models import ScrapingResult, ScrapingConfig

console = Console()

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(console=console, rich_tracebacks=True, show_path=False)]
)
log = logging.getLogger("store77")

BASE_URL = "https://store77.net"


def get_stealth_args():
    return [
        "--disable-blink-features=AutomationControlled",
        "--disable-dev-shm-usage",
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--window-size=1920,1080",
    ]


def extract_brand(name: str) -> Optional[str]:
    brands = {
        "apple": "Apple", "iphone": "Apple", "samsung": "Samsung", "galaxy": "Samsung",
        "xiaomi": "Xiaomi", "google": "Google", "pixel": "Google", "huawei": "Huawei",
        "oneplus": "OnePlus", "poco": "Poco", "redmi": "Xiaomi", "honor": "Honor",
        "realme": "Realme", "oppo": "Oppo", "vivo": "Vivo", "nokia": "Nokia",
    }
    name_lower = name.lower()
    for key, brand in brands.items():
        if key in name_lower:
            return brand
    return None


def parse_price_from_html(html: str) -> Optional[str]:
    patterns = [
        r'<p[^>]*>[\s]*([\d\s]+)\s*₽',
        r'"price":\s*"?([\d]+)"?',
        r'([\d]{4,})\s*₽',
    ]
    for pattern in patterns:
        match = re.search(pattern, html)
        if match:
            price = match.group(1).replace(" ", "").strip()
            if price and len(price) >= 3:
                try:
                    if int(price) > 100:
                        return price
                except:
                    pass
    return None


def parse_variants(tree: HTMLParser) -> dict:
    variants_data = {"storage": [], "ram": [], "colors": []}
    for block in tree.css(".cpinfo_block"):
        title_elem = block.css_first("h4.title_cpinfo_block")
        if not title_elem:
            continue
        title = title_elem.text(strip=True).lower()
        for link in block.css("a.cpinfo_link[data-prop]"):
            data_prop = link.attributes.get("data-prop", "")
            is_active = "active" in link.attributes.get("class", "")
            try:
                prop_data = json.loads(data_prop)
                value = prop_data.get("value", "")
                code = prop_data.get("code", "")
                if "память" in title or "VSTROENNOY" in code:
                    variants_data["storage"].append({"value": value, "is_active": is_active})
                elif "операт" in title:
                    variants_data["ram"].append({"value": value, "is_active": is_active})
            except:
                pass
        for span in block.css("span[data-prop]"):
            data_prop = span.attributes.get("data-prop", "")
            is_active = "active" in span.attributes.get("class", "")
            style = span.attributes.get("style", "")
            hex_match = re.search(r"#([0-9a-fA-F]{6})", style)
            color_hex = hex_match.group(1) if hex_match else None
            try:
                prop_data = json.loads(data_prop)
                if "COLOR" in prop_data.get("code", ""):
                    variants_data["colors"].append({"hex": color_hex, "is_active": is_active})
            except:
                pass
    return variants_data


def parse_specs(tree: HTMLParser) -> dict:
    specs = {}
    tab_mapping = {
        "cardOption0": "general", "cardOption1": "screen",
        "cardOption2": "multimedia", "cardOption3": "connectivity",
        "cardOption4": "memory_processor", "cardOption5": "battery",
        "cardOption6": "other_features", "cardOption7": "additional_info",
    }
    for tab_id, spec_name in tab_mapping.items():
        tab = tree.css_first(f"#{tab_id}")
        if tab:
            spec_dict = {}
            for row in tab.css("tr"):
                cells = row.css("td")
                if len(cells) >= 2:
                    key = cells[0].text(strip=True).strip()
                    value = re.sub(r'\s+', ' ', cells[1].text(strip=True).strip())
                    if key and value:
                        spec_dict[key] = value
            specs[spec_name] = spec_dict
    return specs


def get_url_hash(url: str) -> str:
    parts = url.rstrip("/").split("/")
    return parts[-1] if parts else url


def parse_phone_from_page(page: Page, url: str) -> Optional[dict]:
    html = page.content()
    tree = HTMLParser(html)
    
    name_elem = tree.css_first("h1")
    if not name_elem:
        return None
    
    name = name_elem.text(strip=True)
    if not name.startswith("Телефон"):
        return None
    
    product_code = None
    for p in tree.css("p"):
        if "Код товара" in p.text():
            match = re.search(r"(\d+)", p.text())
            if match:
                product_code = match.group(1)
            break
    
    price = parse_price_from_html(html)
    
    images = []
    for img in tree.css("img[src*='upload']"):
        src = img.attributes.get("src", "")
        if src and "/upload/" in src:
            full_src = f"{BASE_URL}{src}" if src.startswith("/") else src
            if full_src not in images:
                images.append(full_src)
    
    variants_data = parse_variants(tree)
    
    storage = next((s["value"] for s in variants_data["storage"] if s.get("is_active")), None)
    ram = next((r["value"] for r in variants_data["ram"] if r.get("is_active")), None)
    color_hex = next((c.get("hex") for c in variants_data["colors"] if c.get("is_active")), None)
    
    color = None
    color_match = re.search(r"\(([^)]+)\)\s*$", name)
    if color_match:
        color = color_match.group(1).strip()
    
    delivery_price = delivery_time = pickup_time = pickup_location = None
    cashback = warranty = service_life = country = None
    pickup_available = False
    
    for p in tree.css("p"):
        p_text = p.text(strip=True)
        if "Доставка:" in p_text:
            dp_match = re.search(r"(\d+)\s*(?:руб|₽)", p_text)
            if dp_match:
                delivery_price = int(dp_match.group(1))
            if "Завтра" in p_text:
                delivery_time = "Завтра"
            elif "Сегодня" in p_text:
                delivery_time = "Сегодня"
        elif "Самовывоз:" in p_text:
            pickup_available = True
            if "Сегодня" in p_text:
                pickup_time = "Сегодня"
            loc_match = re.search(r"м\.\s*(\w+)", p_text)
            if loc_match:
                pickup_location = f"м. {loc_match.group(1)}"
        elif "Гарантия:" in p_text:
            warranty = p_text.replace("Гарантия:", "").strip()
        elif "Срок службы:" in p_text:
            service_life = p_text.replace("Срок службы:", "").strip()
        elif "Страна изготовитель:" in p_text:
            country = p_text.replace("Страна изготовитель:", "").strip()
    
    for elem in tree.css("p, span, div"):
        text = elem.text(strip=True)
        if "бонус" in text.lower():
            cb_match = re.search(r"(\d+)", text)
            if cb_match:
                cashback = int(cb_match.group(1))
            break
    
    description = None
    desc = tree.css_first("#cardDescription .card_bgsection__content")
    if desc:
        description = desc.text(strip=True)[:2000]
    
    specs = parse_specs(tree)
    brand = extract_brand(name)
    
    return {
        "name": name,
        "url": url,
        "product_code": product_code,
        "price": int(price) if price else 0,
        "brand": brand,
        "current_config": {
            "storage": storage,
            "ram": ram,
            "color": color,
            "color_hex": color_hex,
        },
        "available_options": {
            "storage": [s["value"] for s in variants_data["storage"]],
            "ram": [r["value"] for r in variants_data["ram"]],
            "colors": [c.get("hex") for c in variants_data["colors"] if c.get("hex")],
        },
        "images": {
            "main": images[0] if images else None,
            "gallery": images[:10],
        },
        "delivery": {
            "price": delivery_price,
            "time": delivery_time,
        },
        "pickup": {
            "available": pickup_available,
            "time": pickup_time,
            "location": pickup_location,
        },
        "cashback": cashback,
        "warranty": warranty,
        "service_life": service_life,
        "country": country,
        "description": description,
        "specifications": specs,
        "in_stock": True,
        "scraped_at": datetime.now().isoformat(),
    }


class Store77Scraper:
    def __init__(self, config: Optional[ScrapingConfig] = None):
        self.config = config or ScrapingConfig()
        self.base_url = BASE_URL

    def load_urls_from_json(self, json_path: Path) -> list[str]:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        urls = [phone.get("url") for phone in data.get("phones", []) if phone.get("url")]
        log.info(f"Загружено {len(urls)} URL")
        return urls

    def get_already_scraped(self, output_dir: Path) -> set[str]:
        scraped = set()
        if not output_dir.exists():
            return scraped
        for f in output_dir.glob("*.json"):
            if f.name != "failed_urls.json":
                scraped.add(f.stem)
        return scraped

    def filter_urls(self, urls: list[str], output_dir: Path) -> list[str]:
        already_done = self.get_already_scraped(output_dir)
        if not already_done:
            return urls
        filtered = [url for url in urls if get_url_hash(url) not in already_done]
        skipped = len(urls) - len(filtered)
        if skipped > 0:
            log.info(f"Пропущено {skipped} уже спарсенных, осталось {len(filtered)}")
        return filtered

    def save_failed_urls(self, failed_urls: list[str], output_dir: Path):
        failed_file = output_dir / "failed_urls.json"
        existing = []
        if failed_file.exists():
            try:
                with open(failed_file, "r", encoding="utf-8") as f:
                    existing = json.load(f).get("urls", [])
            except:
                pass
        all_failed = list(set(existing + failed_urls))
        with open(failed_file, "w", encoding="utf-8") as f:
            json.dump({"updated_at": datetime.now().isoformat(), "count": len(all_failed), "urls": all_failed}, f, ensure_ascii=False, indent=2)
        log.info(f"Failed: {len(all_failed)} URLs")

    def load_failed_urls(self, output_dir: Path) -> list[str]:
        failed_file = output_dir / "failed_urls.json"
        if not failed_file.exists():
            return []
        try:
            with open(failed_file, "r", encoding="utf-8") as f:
                return json.load(f).get("urls", [])
        except:
            return []

    def scrape_sequential(self, urls: list[str], output_dir: Path, skip_existing: bool = True) -> ScrapingResult:
        start_time = datetime.now()
        output_dir.mkdir(parents=True, exist_ok=True)
        
        if skip_existing:
            urls = self.filter_urls(urls, output_dir)
        
        if not urls:
            log.info("Все телефоны уже спарсены!")
            return ScrapingResult(total_phones=0, scraped_phones=0, duration_seconds=0)
        
        log.info(f"Запуск: {len(urls)} телефонов, ОДИН браузер")
        log.info(f"Папка: {output_dir}")
        log.info(f"Headless: {self.config.headless}")
        
        pw = sync_playwright().start()
        browser = pw.chromium.launch(
            headless=self.config.headless,
            args=get_stealth_args(),
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="ru-RU",
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
        page = context.new_page()
        
        success_count = 0
        failed_urls = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("[green]Парсинг...", total=len(urls))
            
            for i, url in enumerate(urls):
                try:
                    time.sleep(random.uniform(1.0, 2.0))
                    
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_selector("h1", timeout=30000)
                    time.sleep(random.uniform(0.5, 1.0))
                    
                    phone_data = parse_phone_from_page(page, url)
                    
                    if phone_data:
                        url_hash = get_url_hash(url)
                        filepath = output_dir / f"{url_hash}.json"
                        with open(filepath, "w", encoding="utf-8") as f:
                            json.dump(phone_data, f, ensure_ascii=False, indent=2)
                        
                        success_count += 1
                        name = phone_data["name"][:40]
                        price = phone_data["price"]
                        log.info(f"✓ [{success_count}] {name} - {price}₽")
                    else:
                        failed_urls.append(url)
                        log.warning(f"✗ Не телефон или нет h1")
                        
                except Exception as e:
                    failed_urls.append(url)
                    error = str(e)[:60]
                    log.warning(f"✗ {error}")
                    time.sleep(3)
                
                progress.advance(task)
        
        page.close()
        context.close()
        browser.close()
        pw.stop()
        
        if failed_urls:
            self.save_failed_urls(failed_urls, output_dir)
        
        duration = (datetime.now() - start_time).total_seconds()
        total_files = len(self.get_already_scraped(output_dir))
        
        log.info(f"Готово! +{success_count}, Ошибок: {len(failed_urls)}, Всего файлов: {total_files}")
        
        return ScrapingResult(
            total_phones=len(urls),
            scraped_phones=success_count,
            failed_urls=failed_urls,
            duration_seconds=duration,
            phones=[],
        )

    def retry_failed(self, output_dir: Path) -> ScrapingResult:
        failed_urls = self.load_failed_urls(output_dir)
        if not failed_urls:
            log.info("Нет failed URLs")
            return ScrapingResult(total_phones=0, scraped_phones=0, duration_seconds=0)
        
        log.info(f"Повтор {len(failed_urls)} failed URLs")
        return self.scrape_sequential(failed_urls, output_dir, skip_existing=True)

    def scrape_single_phone(self, url: str) -> Optional[dict]:
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=self.config.headless, args=get_stealth_args())
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="ru-RU",
        )
        page = context.new_page()
        
        result = None
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("h1", timeout=30000)
            time.sleep(1)
            result = parse_phone_from_page(page, url)
        except Exception as e:
            log.error(f"Ошибка: {e}")
        finally:
            page.close()
            context.close()
            browser.close()
            pw.stop()
        
        return result
