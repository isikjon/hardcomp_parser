"""CLI интерфейс для парсера Regard.ru"""

import asyncio
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console

from regard_scraper.config import ScraperConfig
from regard_scraper.scraper import RegardScraper
from regard_scraper.logger import log, show_banner

app = typer.Typer(
    name="regard-scraper",
    help="🚀 Быстрый парсер Regard.ru - 90K+ товаров",
    add_completion=False,
)
console = Console()


@app.command("all")
def scrape_all(
    output_dir: Path = typer.Option(
        Path("catalog_data/regard"),
        "--output", "-o",
        help="Папка для сохранения данных"
    ),
    proxy_file: Optional[Path] = typer.Option(
        None,
        "--proxies", "-p",
        help="Файл с прокси (ip:port:login:password)"
    ),
    concurrent: int = typer.Option(
        20,
        "--concurrent", "-c",
        help="Количество параллельных запросов"
    ),
    batch_size: int = typer.Option(
        100,
        "--batch", "-b",
        help="Размер пакета товаров"
    ),
    limit: Optional[int] = typer.Option(
        None,
        "--limit", "-l",
        help="Ограничить количество категорий"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Показывать полный путь к каждому файлу"
    ),
):
    """
    🔥 Парсинг ВСЕГО каталога Regard.ru (REALTIME MODE)
    
    Каждый товар сохраняется МГНОВЕННО в отдельный JSON файл.
    
    Примеры:
    
        python -m regard_scraper all
        
        python -m regard_scraper all --proxies proxies.txt
        
        python -m regard_scraper all --limit 3 --verbose  # Тест с детальным логом
    """
    import logging
    
    if verbose:
        logging.getLogger("regard").setLevel(logging.DEBUG)
    
    config = ScraperConfig(
        output_dir=output_dir,
        proxy_file=proxy_file,
        concurrent_requests=concurrent,
        batch_size=batch_size,
    )
    
    scraper = RegardScraper(config)
    asyncio.run(scraper.run(limit_categories=limit))


@app.command("category")
def scrape_category(
    category_id: int = typer.Argument(..., help="ID категории"),
    output_dir: Path = typer.Option(
        Path("catalog_data/regard"),
        "--output", "-o",
        help="Папка для сохранения"
    ),
    proxy_file: Optional[Path] = typer.Option(
        None,
        "--proxies", "-p",
        help="Файл с прокси"
    ),
):
    """
    📁 Парсинг одной категории
    
    Примеры:
    
        python -m regard_scraper category 1015  # SSD накопители
        
        python -m regard_scraper category 1001  # Процессоры
    """
    config = ScraperConfig(
        output_dir=output_dir,
        proxy_file=proxy_file,
    )
    
    scraper = RegardScraper(config)
    asyncio.run(scraper.run_single_category(category_id))


@app.command("products")
def scrape_products(
    ids: str = typer.Argument(..., help="ID товаров через запятую"),
    output_dir: Path = typer.Option(
        Path("catalog_data/regard"),
        "--output", "-o",
        help="Папка для сохранения"
    ),
):
    """
    📦 Парсинг товаров по ID
    
    Примеры:
    
        python -m regard_scraper products 687385,73872,12345
    """
    product_ids = [int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
    
    if not product_ids:
        console.print("[red]Ошибка: укажите хотя бы один ID товара[/red]")
        raise typer.Exit(1)
    
    config = ScraperConfig(output_dir=output_dir)
    scraper = RegardScraper(config)
    asyncio.run(scraper.run_products_by_ids(product_ids))


@app.command("categories")
def list_categories(
    output_file: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Файл для сохранения"
    ),
    full: bool = typer.Option(
        False,
        "--full", "-f",
        help="Загрузить ВСЕ категории с подкатегориями"
    ),
):
    """
    📋 Показать список категорий
    
    Примеры:
    
        python -m regard_scraper categories          # Только популярные
        
        python -m regard_scraper categories --full   # ВСЕ категории с подкатегориями
    """
    from regard_scraper.api_client import RegardAPIClient
    import json
    
    async def fetch():
        config = ScraperConfig()
        show_banner()
        
        async with RegardAPIClient(config) as client:
            if full:
                # Загружаем ВСЕ категории
                root_cats = await client.get_root_categories()
                
                all_categories = {}
                total_products = 0
                
                console.print("\n[bold cyan]📁 ВСЕ категории каталога:[/bold cyan]\n")
                
                for root_cat in root_cats:
                    cat_id = root_cat.get("id")
                    title = root_cat.get("title")
                    count = root_cat.get("goods_count", 0)
                    subcats = root_cat.get("subcategories", [])
                    
                    console.print(f"[bold cyan]{title}[/bold cyan] [dim]({count:,} товаров)[/dim]")
                    
                    all_categories[cat_id] = root_cat
                    
                    for subcat in subcats[:10]:  # Показываем первые 10
                        sub_id = subcat.get("id")
                        sub_title = subcat.get("title", "")
                        sub_count = subcat.get("goods_count", 0)
                        total_products += sub_count
                        console.print(f"  [dim]├─[/dim] {sub_title} [dim]({sub_count:,})[/dim]")
                        all_categories[sub_id] = subcat
                    
                    if len(subcats) > 10:
                        console.print(f"  [dim]└─ ... ещё {len(subcats) - 10} подкатегорий[/dim]")
                    console.print()
                
                console.print(f"\n[green]✓[/green] Всего категорий: [bold]{len(all_categories)}[/bold]")
                console.print(f"[green]✓[/green] Товаров ~: [bold]{total_products:,}[/bold]")
                
                if output_file:
                    with open(output_file, "w", encoding="utf-8") as f:
                        json.dump(all_categories, f, ensure_ascii=False, indent=2)
                    console.print(f"[green]✓[/green] Сохранено в {output_file}")
            else:
                # Только популярные
                categories = await client.get_catalog_categories()
                
                console.print("\n[bold cyan]📁 Популярные категории:[/bold cyan]\n")
                
                for cat in categories:
                    cat_id = cat.get("id")
                    title = cat.get("title")
                    popularity = cat.get("popularity", 0)
                    console.print(f"  [cyan]{cat_id:>6}[/cyan] │ {title} [dim]({popularity} товаров)[/dim]")
                
                console.print(f"\n[yellow]💡 Для полного списка: python -m regard_scraper categories --full[/yellow]")
                
                if output_file:
                    with open(output_file, "w", encoding="utf-8") as f:
                        json.dump(categories, f, ensure_ascii=False, indent=2)
                    console.print(f"\n[green]✓[/green] Сохранено в {output_file}")
    
    asyncio.run(fetch())


@app.command("test")
def test_connection(
    proxy_file: Optional[Path] = typer.Option(
        None,
        "--proxies", "-p",
        help="Файл с прокси для теста"
    ),
):
    """
    🧪 Тест подключения к API
    """
    from regard_scraper.api_client import RegardAPIClient
    
    async def test():
        config = ScraperConfig(proxy_file=proxy_file)
        show_banner()
        
        console.print("\n[cyan]🔍 Тестирование подключения...[/cyan]\n")
        
        try:
            async with RegardAPIClient(config) as client:
                # Тест 1: Получение категорий
                console.print("  [cyan]→[/cyan] Запрос категорий...")
                cats = await client.get_catalog_categories()
                console.print(f"  [green]✓[/green] Категорий получено: {len(cats)}")
                
                # Тест 2: Получение товаров
                console.print("  [cyan]→[/cyan] Запрос товаров...")
                products = await client.get_products_list(category_id=1015, length=5)
                count = len(products.get("data", []))
                total = products.get("recordsFiltered", 0)
                console.print(f"  [green]✓[/green] Товаров получено: {count} из {total}")
                
                # Показываем пример товара
                if products.get("data"):
                    sample = products["data"][0]
                    console.print(f"\n  [bold]Пример товара:[/bold]")
                    console.print(f"    ID: {sample.get('id')}")
                    console.print(f"    Название: {sample.get('title')}")
                    console.print(f"    Цена: {sample.get('price')} ₽")
                    console.print(f"    Бренд: {sample.get('vendor')}")
                
                console.print("\n[bold green]✓ Все тесты пройдены![/bold green]")
                
        except Exception as e:
            console.print(f"\n[bold red]✗ Ошибка: {e}[/bold red]")
            raise typer.Exit(1)
    
    asyncio.run(test())


@app.command("export")
def export_data(
    input_dir: Path = typer.Argument(..., help="Папка с данными"),
    format: str = typer.Option(
        "csv",
        "--format", "-f",
        help="Формат экспорта: csv, xlsx, json"
    ),
    output_file: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Имя выходного файла"
    ),
):
    """
    📤 Экспорт данных в CSV/XLSX/JSON
    
    Примеры:
    
        python -m regard_scraper export catalog_data/regard --format csv
        
        python -m regard_scraper export catalog_data/regard --format xlsx -o products.xlsx
    """
    import json
    from datetime import datetime
    
    if not input_dir.exists():
        console.print(f"[red]Папка не найдена: {input_dir}[/red]")
        raise typer.Exit(1)
    
    # Собираем все товары
    products = []
    
    console.print(f"[cyan]📂 Сканирование {input_dir}...[/cyan]")
    
    for json_file in input_dir.rglob("*.json"):
        if json_file.name.startswith("_"):
            continue
        
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "id" in data and "title" in data:
                    products.append(data)
        except Exception:
            pass
    
    console.print(f"[green]✓[/green] Найдено товаров: {len(products)}")
    
    if not products:
        console.print("[yellow]Нет товаров для экспорта[/yellow]")
        return
    
    # Определяем имя файла
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = Path(f"regard_export_{timestamp}.{format}")
    
    # Экспорт
    if format == "csv":
        import csv
        
        # Определяем колонки
        columns = ["id", "title", "vendor", "price", "price_old", "category_name", "url", "brief"]
        
        with open(output_file, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for product in products:
                writer.writerow(product)
        
        console.print(f"[green]✓[/green] CSV экспортирован: {output_file}")
        
    elif format == "xlsx":
        try:
            import openpyxl
            from openpyxl import Workbook
            
            wb = Workbook()
            ws = wb.active
            ws.title = "Products"
            
            # Заголовки
            headers = ["ID", "Название", "Бренд", "Цена", "Старая цена", "Категория", "URL", "Описание"]
            ws.append(headers)
            
            # Данные
            for p in products:
                ws.append([
                    p.get("id"),
                    p.get("title"),
                    p.get("vendor"),
                    p.get("price"),
                    p.get("price_old"),
                    p.get("category_name"),
                    p.get("url"),
                    p.get("brief"),
                ])
            
            wb.save(output_file)
            console.print(f"[green]✓[/green] XLSX экспортирован: {output_file}")
            
        except ImportError:
            console.print("[red]Для XLSX нужно установить: pip install openpyxl[/red]")
            raise typer.Exit(1)
            
    elif format == "json":
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(products, f, ensure_ascii=False, indent=2)
        console.print(f"[green]✓[/green] JSON экспортирован: {output_file}")
    
    else:
        console.print(f"[red]Неизвестный формат: {format}[/red]")
        raise typer.Exit(1)


@app.command("check")
def check_scraped(
    output_dir: Path = typer.Argument(
        Path("catalog_data_full"),
        help="Папка с спарсенными данными"
    ),
):
    """
    🔍 Проверка полноты парсинга
    
    Сравнивает количество спарсенных товаров с ожидаемым.
    
    Примеры:
    
        python -m regard_scraper check catalog_data_full
        
        python -m regard_scraper check ../catalog_data_full
    """
    from regard_scraper.checker import run_checker
    
    asyncio.run(run_checker(output_dir))


def main():
    app()


if __name__ == "__main__":
    main()

