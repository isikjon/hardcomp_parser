import json
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from store77_scraper.scraper import Store77Scraper, get_url_hash
from store77_scraper.models import ScrapingConfig, ScrapingResult

app = typer.Typer(name="store77-scraper", help="Парсер телефонов store77.net")
console = Console()

OUTPUT_DIR = Path("catalog_data/phones")


@app.command()
def scrape(
    json_file: Path = typer.Argument(..., help="JSON файл с URL"),
    output_dir: Path = typer.Option(OUTPUT_DIR, "--output", "-o", help="Папка для файлов"),
    headless: bool = typer.Option(False, "--headless/--no-headless", help="Скрытый браузер"),
    fresh: bool = typer.Option(False, "--fresh", "-f", help="Начать заново"),
):
    """Парсинг телефонов - один браузер, по очереди."""
    
    if not json_file.exists():
        console.print(f"[red]Файл не найден: {json_file}[/red]")
        raise typer.Exit(1)

    config = ScrapingConfig(headless=headless, parse_variants=True)
    scraper = Store77Scraper(config)
    
    already_done = len(scraper.get_already_scraped(output_dir))
    
    console.print(Panel.fit(
        "[bold cyan]Store77 Phone Scraper[/bold cyan]\n"
        f"[dim]Source: {json_file}[/dim]\n"
        f"[dim]Headless: {headless}[/dim]\n"
        f"[dim]Output: {output_dir}/[/dim]\n"
        f"[green]Уже спарсено: {already_done} файлов[/green]",
        border_style="cyan"
    ))

    urls = scraper.load_urls_from_json(json_file)
    result = scraper.scrape_sequential(urls, output_dir=output_dir, skip_existing=not fresh)
    display_results(result, output_dir)


@app.command()
def retry(
    output_dir: Path = typer.Option(OUTPUT_DIR, "--output", "-o", help="Папка с файлами"),
    headless: bool = typer.Option(False, "--headless/--no-headless", help="Скрытый браузер"),
):
    """Повторить failed URLs."""
    
    config = ScrapingConfig(headless=headless, parse_variants=True)
    scraper = Store77Scraper(config)
    
    failed_urls = scraper.load_failed_urls(output_dir)
    
    console.print(Panel.fit(
        "[bold yellow]Retry Failed URLs[/bold yellow]\n"
        f"[dim]Failed URLs: {len(failed_urls)}[/dim]\n"
        f"[dim]Output: {output_dir}/[/dim]",
        border_style="yellow"
    ))
    
    if not failed_urls:
        console.print("[green]Нет failed URLs![/green]")
        return
    
    result = scraper.retry_failed(output_dir)
    display_results(result, output_dir)


@app.command()
def status(
    output_dir: Path = typer.Option(OUTPUT_DIR, "--output", "-o", help="Папка с файлами"),
    source: Optional[Path] = typer.Option(None, "--source", "-s", help="JSON для сравнения"),
):
    """Показать статус парсинга."""
    
    if not output_dir.exists():
        console.print(f"[red]Папка не найдена: {output_dir}[/red]")
        return
    
    config = ScrapingConfig()
    scraper = Store77Scraper(config)
    
    scraped = scraper.get_already_scraped(output_dir)
    failed = scraper.load_failed_urls(output_dir)
    
    total_source = 0
    remaining = "?"
    if source and source.exists():
        urls = scraper.load_urls_from_json(source)
        total_source = len(urls)
        remaining = len([u for u in urls if get_url_hash(u) not in scraped])
    
    table = Table(title="Статус парсинга")
    table.add_column("Метрика", style="cyan")
    table.add_column("Значение", style="green")
    
    table.add_row("Папка", str(output_dir))
    table.add_row("Спарсено", str(len(scraped)))
    table.add_row("Failed", str(len(failed)))
    if total_source:
        table.add_row("Всего URL", str(total_source))
        table.add_row("Осталось", str(remaining))
        progress = (len(scraped) / total_source) * 100 if total_source else 0
        table.add_row("Прогресс", f"{progress:.1f}%")
    
    console.print(table)


@app.command()
def test(
    url: str = typer.Argument(..., help="URL телефона"),
    headless: bool = typer.Option(False, "--headless/--no-headless"),
):
    """Тест одного телефона."""
    
    config = ScrapingConfig(headless=headless, parse_variants=True)
    scraper = Store77Scraper(config)
    
    console.print(f"[cyan]Парсинг: {url}[/cyan]")
    phone = scraper.scrape_single_phone(url)

    if phone:
        console.print(Panel.fit(
            f"[bold green]Успешно![/bold green]\n"
            f"[cyan]Название:[/cyan] {phone['name']}\n"
            f"[cyan]Код:[/cyan] {phone.get('product_code')}\n"
            f"[cyan]Цена:[/cyan] {phone['price']} ₽\n"
            f"[cyan]Бренд:[/cyan] {phone.get('brand')}\n"
            f"[cyan]Память:[/cyan] {phone['current_config'].get('storage')}\n"
            f"[cyan]Цвет:[/cyan] {phone['current_config'].get('color')}",
            title="Телефон"
        ))

        specs = phone.get("specifications", {})
        if specs.get("general"):
            console.print("\n[bold]Характеристики:[/bold]")
            for k, v in list(specs["general"].items())[:5]:
                console.print(f"  {k}: {v}")
    else:
        console.print("[red]Не удалось спарсить[/red]")


def display_results(result: ScrapingResult, output_dir: Path):
    table = Table(title="Результаты")
    table.add_column("Метрика", style="cyan")
    table.add_column("Значение", style="green")

    table.add_row("Обработано", str(result.total_phones))
    table.add_row("Успешно", str(result.scraped_phones))
    table.add_row("Ошибок", str(len(result.failed_urls)))
    table.add_row("Время", f"{result.duration_seconds:.1f} сек")
    if result.total_phones > 0:
        table.add_row("Успешность", f"{result.success_rate:.1f}%")

    console.print(table)
    
    files_count = len(list(output_dir.glob("*.json"))) - (1 if (output_dir / "failed_urls.json").exists() else 0)
    console.print(f"\n[bold green]Всего файлов: {files_count}[/bold green]")
    
    if result.failed_urls:
        console.print(f"[yellow]Failed сохранены в {output_dir}/failed_urls.json[/yellow]")


if __name__ == "__main__":
    app()
