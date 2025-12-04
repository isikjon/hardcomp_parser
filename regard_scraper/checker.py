#!/usr/bin/env python
"""Чекер для проверки полноты парсинга"""

import json
import asyncio
from pathlib import Path
from typing import Optional
from collections import defaultdict

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from regard_scraper.config import ScraperConfig
from regard_scraper.api_client import RegardAPIClient

console = Console()


def count_json_files(directory: Path) -> dict[str, int]:
    """Подсчёт JSON файлов в каждой папке"""
    counts = {}
    
    if not directory.exists():
        return counts
    
    for folder in directory.iterdir():
        if folder.is_dir():
            # Считаем JSON файлы (исключаем _category_info.json)
            json_files = list(folder.glob("*.json"))
            product_files = [f for f in json_files if not f.name.startswith("_")]
            counts[folder.name] = len(product_files)
            
            # Рекурсивно для подпапок
            for subfolder in folder.iterdir():
                if subfolder.is_dir():
                    sub_json = list(subfolder.glob("*.json"))
                    sub_products = [f for f in sub_json if not f.name.startswith("_")]
                    counts[subfolder.name] = len(sub_products)
    
    return counts


async def get_expected_counts(config: ScraperConfig) -> dict[str, dict]:
    """Получить ожидаемое количество товаров из API"""
    expected = {}
    
    async with RegardAPIClient(config) as client:
        console.print("\n[cyan]→[/cyan] Загрузка актуальных данных с сайта...\n")
        
        root_cats = await client.get_root_categories()
        
        for cat in root_cats:
            cat_id = cat.get("id")
            title = cat.get("title", str(cat_id))
            goods_count = cat.get("goods_count", 0)
            
            # Получаем точное количество через API
            try:
                response = await client.get_products_list(
                    category_id=cat_id, 
                    start=0, 
                    length=1
                )
                actual_total = response.get("recordsFiltered", goods_count)
            except:
                actual_total = goods_count
            
            expected[title] = {
                "id": cat_id,
                "expected": actual_total,
                "seo_url": cat.get("seo_url", ""),
            }
    
    return expected


def check_scraped_data(output_dir: Path) -> dict[str, int]:
    """Проверка спарсенных данных"""
    scraped = {}
    
    if not output_dir.exists():
        console.print(f"[red]✗[/red] Папка не существует: {output_dir}")
        return scraped
    
    # Считаем файлы в каждой категории
    for folder in sorted(output_dir.iterdir()):
        if folder.is_dir() and not folder.name.startswith("_"):
            # Считаем все JSON файлы рекурсивно
            all_json = list(folder.rglob("*.json"))
            product_files = [f for f in all_json if not f.name.startswith("_")]
            
            # Используем имя папки как ключ
            folder_name = folder.name.replace("_", " ")
            scraped[folder_name] = len(product_files)
    
    return scraped


async def run_checker(output_dir: Path = Path("catalog_data_full")):
    """Запуск проверки"""
    console.print(Panel.fit(
        "[bold cyan]🔍 CHECKER - Проверка полноты парсинга[/bold cyan]",
        border_style="cyan"
    ))
    
    # Получаем ожидаемые данные
    config = ScraperConfig()
    expected = await get_expected_counts(config)
    
    # Считаем спарсенные
    console.print(f"\n[cyan]→[/cyan] Анализ папки: [bold]{output_dir}[/bold]\n")
    scraped = check_scraped_data(output_dir)
    
    # Создаём таблицу
    table = Table(
        title="📊 Результаты проверки",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
    )
    
    table.add_column("Категория", style="white", width=45)
    table.add_column("Ожидалось", justify="right", style="yellow")
    table.add_column("Спарсено", justify="right", style="green")
    table.add_column("Разница", justify="right")
    table.add_column("Статус", justify="center")
    
    total_expected = 0
    total_scraped = 0
    total_missing = 0
    
    # Сопоставляем категории
    for title, data in sorted(expected.items()):
        exp_count = data["expected"]
        
        # Ищем соответствующую папку (с заменой пробелов на _)
        folder_variants = [
            title,
            title.replace(" ", "_"),
            title.replace(" ", " "),
        ]
        
        scr_count = 0
        for variant in folder_variants:
            if variant in scraped:
                scr_count = scraped[variant]
                break
            # Попробуем найти похожую папку
            for scr_name, scr_val in scraped.items():
                if scr_name.replace("_", " ").lower() == title.lower():
                    scr_count = scr_val
                    break
        
        diff = exp_count - scr_count
        total_expected += exp_count
        total_scraped += scr_count
        total_missing += max(0, diff)
        
        # Статус
        if diff <= 0:
            status = "[green]✓ OK[/green]"
            diff_str = f"[green]+{abs(diff)}[/green]" if diff < 0 else "[green]0[/green]"
        elif diff < exp_count * 0.05:  # <5% недостачи
            status = "[yellow]~ ПОЧТИ[/yellow]"
            diff_str = f"[yellow]-{diff}[/yellow]"
        else:
            status = "[red]✗ МАЛО[/red]"
            diff_str = f"[red]-{diff}[/red]"
        
        table.add_row(
            title[:44],
            f"{exp_count:,}",
            f"{scr_count:,}",
            diff_str,
            status,
        )
    
    # Итого
    table.add_section()
    total_diff = total_expected - total_scraped
    total_status = "[green]✓[/green]" if total_diff <= 0 else f"[red]-{total_diff:,}[/red]"
    
    table.add_row(
        "[bold]ИТОГО[/bold]",
        f"[bold]{total_expected:,}[/bold]",
        f"[bold]{total_scraped:,}[/bold]",
        f"[bold]{total_status}[/bold]",
        "",
        style="bold"
    )
    
    console.print(table)
    
    # Показываем недостающие категории
    if total_missing > 0:
        console.print(f"\n[yellow]⚠ Недостаёт {total_missing:,} товаров[/yellow]")
        console.print("\n[cyan]Команда для допарсинга:[/cyan]")
        console.print("[dim]python -m regard_scraper all --output catalog_data_full[/dim]")
    else:
        console.print(f"\n[green]✓ Все товары спарсены! ({total_scraped:,})[/green]")
    
    # Показываем папки которые не в списке expected
    extra_folders = set(scraped.keys()) - set(e.replace(" ", " ") for e in expected.keys())
    if extra_folders:
        console.print(f"\n[dim]Дополнительные папки: {', '.join(extra_folders)}[/dim]")
    
    return {
        "expected": total_expected,
        "scraped": total_scraped,
        "missing": total_missing,
        "categories": expected,
    }


def main():
    """CLI entry point"""
    import sys
    
    output_dir = Path("../catalog_data_full")
    if len(sys.argv) > 1:
        output_dir = Path(sys.argv[1])
    
    asyncio.run(run_checker(output_dir))


if __name__ == "__main__":
    main()

