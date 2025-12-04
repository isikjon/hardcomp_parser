"""Модуль экспорта данных в различные форматы"""

import json
import csv
from pathlib import Path
from typing import Optional
from datetime import datetime
from regard_scraper.models import Product
from regard_scraper.logger import log, console


class DataExporter:
    """Экспорт данных в CSV, XLSX, JSON"""
    
    @staticmethod
    def collect_products(input_dir: Path) -> list[dict]:
        """Собрать все товары из директории"""
        products = []
        
        for json_file in input_dir.rglob("*.json"):
            if json_file.name.startswith("_"):
                continue
            
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "id" in data and "title" in data:
                        products.append(data)
            except Exception as e:
                log.warning(f"Ошибка чтения {json_file}: {e}")
        
        return products
    
    @staticmethod
    def to_csv(products: list[dict], output_file: Path, columns: Optional[list[str]] = None):
        """Экспорт в CSV"""
        if not columns:
            columns = [
                "id", "title", "full_title", "vendor", "vendor_code",
                "price", "price_old", "bonus",
                "category_id", "category_name", "group_name",
                "main_photo", "brief", "description",
                "reviews_count", "reviews_stars", "popularity",
                "in_stock", "url", "scraped_at"
            ]
        
        with open(output_file, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            
            for product in products:
                # Преобразуем списки в строки
                row = {}
                for col in columns:
                    value = product.get(col, "")
                    if isinstance(value, list):
                        value = "; ".join(str(v) for v in value)
                    row[col] = value
                writer.writerow(row)
        
        log.info(f"[green]✓[/green] CSV: {output_file} ({len(products)} записей)")
    
    @staticmethod
    def to_xlsx(products: list[dict], output_file: Path):
        """Экспорт в Excel"""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            log.error("Для XLSX установите: pip install openpyxl")
            return
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Товары"
        
        # Заголовки
        headers = [
            "ID", "Название", "Полное название", "Бренд", "Артикул",
            "Цена", "Старая цена", "Бонусы",
            "ID категории", "Категория", "Группа",
            "Фото", "Краткое описание",
            "Отзывов", "Рейтинг", "Популярность",
            "В наличии", "URL"
        ]
        
        # Стили заголовков
        header_fill = PatternFill(start_color="0066CC", end_color="0066CC", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        
        # Данные
        for row_idx, p in enumerate(products, 2):
            ws.cell(row=row_idx, column=1, value=p.get("id"))
            ws.cell(row=row_idx, column=2, value=p.get("title"))
            ws.cell(row=row_idx, column=3, value=p.get("full_title"))
            ws.cell(row=row_idx, column=4, value=p.get("vendor"))
            ws.cell(row=row_idx, column=5, value=p.get("vendor_code"))
            ws.cell(row=row_idx, column=6, value=p.get("price"))
            ws.cell(row=row_idx, column=7, value=p.get("price_old"))
            ws.cell(row=row_idx, column=8, value=p.get("bonus"))
            ws.cell(row=row_idx, column=9, value=p.get("category_id"))
            ws.cell(row=row_idx, column=10, value=p.get("category_name"))
            ws.cell(row=row_idx, column=11, value=p.get("group_name"))
            ws.cell(row=row_idx, column=12, value=p.get("main_photo"))
            ws.cell(row=row_idx, column=13, value=p.get("brief", "")[:500] if p.get("brief") else "")
            ws.cell(row=row_idx, column=14, value=p.get("reviews_count"))
            ws.cell(row=row_idx, column=15, value=p.get("reviews_stars"))
            ws.cell(row=row_idx, column=16, value=p.get("popularity"))
            ws.cell(row=row_idx, column=17, value="Да" if p.get("in_stock") else "Нет")
            ws.cell(row=row_idx, column=18, value=p.get("url"))
        
        # Автоширина колонок
        for col in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 15
        
        # Фиксируем заголовок
        ws.freeze_panes = "A2"
        
        wb.save(output_file)
        log.info(f"[green]✓[/green] XLSX: {output_file} ({len(products)} записей)")
    
    @staticmethod
    def to_json(products: list[dict], output_file: Path, minified: bool = False):
        """Экспорт в JSON"""
        with open(output_file, "w", encoding="utf-8") as f:
            if minified:
                json.dump(products, f, ensure_ascii=False)
            else:
                json.dump(products, f, ensure_ascii=False, indent=2)
        
        log.info(f"[green]✓[/green] JSON: {output_file} ({len(products)} записей)")
    
    @staticmethod
    def create_summary(products: list[dict], output_file: Path):
        """Создать сводный отчёт"""
        from collections import Counter
        
        # Статистика
        total = len(products)
        total_price = sum(p.get("price", 0) for p in products)
        avg_price = total_price / total if total > 0 else 0
        
        # По брендам
        brands = Counter(p.get("vendor", "Unknown") for p in products)
        top_brands = brands.most_common(20)
        
        # По категориям
        categories = Counter(p.get("category_name", "Unknown") for p in products)
        top_categories = categories.most_common(20)
        
        # По наличию
        in_stock = sum(1 for p in products if p.get("in_stock"))
        
        summary = {
            "generated_at": datetime.now().isoformat(),
            "statistics": {
                "total_products": total,
                "in_stock": in_stock,
                "out_of_stock": total - in_stock,
                "total_value": total_price,
                "average_price": round(avg_price, 2),
                "unique_brands": len(brands),
                "unique_categories": len(categories),
            },
            "top_brands": [{"brand": b, "count": c} for b, c in top_brands],
            "top_categories": [{"category": c, "count": n} for c, n in top_categories],
            "price_ranges": {
                "0-1000": sum(1 for p in products if 0 <= p.get("price", 0) < 1000),
                "1000-5000": sum(1 for p in products if 1000 <= p.get("price", 0) < 5000),
                "5000-10000": sum(1 for p in products if 5000 <= p.get("price", 0) < 10000),
                "10000-50000": sum(1 for p in products if 10000 <= p.get("price", 0) < 50000),
                "50000+": sum(1 for p in products if p.get("price", 0) >= 50000),
            }
        }
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        
        log.info(f"[green]✓[/green] Сводка: {output_file}")
        
        # Выводим в консоль
        console.print("\n[bold cyan]📊 Сводка:[/bold cyan]")
        console.print(f"  Товаров: {total:,}")
        console.print(f"  В наличии: {in_stock:,} ({in_stock/total*100:.1f}%)")
        console.print(f"  Средняя цена: {avg_price:,.0f} ₽")
        console.print(f"  Брендов: {len(brands)}")
        console.print(f"  Категорий: {len(categories)}")

