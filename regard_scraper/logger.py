"""Красивое логирование с прогресс-барами"""

import logging
import sys
from datetime import datetime, timedelta
from typing import Optional
from rich.console import Console
from rich.progress import (
    Progress, 
    SpinnerColumn, 
    TextColumn, 
    BarColumn, 
    TaskProgressColumn,
    TimeRemainingColumn,
    TimeElapsedColumn,
    MofNCompleteColumn,
)
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.text import Text

console = Console()


def setup_logger(name: str = "regard", level: int = logging.INFO) -> logging.Logger:
    """Настройка красивого логгера"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Удаляем старые обработчики
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Rich handler для консоли
    rich_handler = RichHandler(
        console=console,
        rich_tracebacks=True,
        show_path=False,
        show_time=True,
        markup=True,
    )
    rich_handler.setLevel(level)
    
    # Формат
    formatter = logging.Formatter("%(message)s", datefmt="[%X]")
    rich_handler.setFormatter(formatter)
    
    logger.addHandler(rich_handler)
    
    # Файловый логгер
    file_handler = logging.FileHandler(
        f"regard_scraper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    return logger


log = setup_logger()


def create_progress() -> Progress:
    """Создание прогресс-бара"""
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(bar_width=40),
        TaskProgressColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console,
        expand=False,
    )


def show_banner():
    """Показать красивый баннер"""
    banner = """
[bold cyan]╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║   ██████╗ ███████╗ ██████╗  █████╗ ██████╗ ██████╗              ║
║   ██╔══██╗██╔════╝██╔════╝ ██╔══██╗██╔══██╗██╔══██╗             ║
║   ██████╔╝█████╗  ██║  ███╗███████║██████╔╝██║  ██║             ║
║   ██╔══██╗██╔══╝  ██║   ██║██╔══██║██╔══██╗██║  ██║             ║
║   ██║  ██║███████╗╚██████╔╝██║  ██║██║  ██║██████╔╝             ║
║   ╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝              ║
║                                                                  ║
║           [bold white]UNIVERSAL SCRAPER v1.0[/bold white]                             ║
║           [dim]90K+ Products • Async • Proxies[/dim]                     ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝[/bold cyan]
"""
    console.print(banner)


def show_config_panel(config: dict):
    """Показать панель с конфигурацией"""
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Key", style="cyan")
    table.add_column("Value", style="green")
    
    for key, value in config.items():
        table.add_row(key, str(value))
    
    panel = Panel(
        table,
        title="[bold]⚙️  Конфигурация[/bold]",
        border_style="blue",
        padding=(1, 2),
    )
    console.print(panel)


def show_stats_panel(stats: dict):
    """Показать панель со статистикой"""
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Metric", style="cyan", width=25)
    table.add_column("Value", style="green bold")
    
    for key, value in stats.items():
        if isinstance(value, float):
            value = f"{value:.2f}"
        table.add_row(key, str(value))
    
    panel = Panel(
        table,
        title="[bold]📊  Результаты[/bold]",
        border_style="green",
        padding=(1, 2),
    )
    console.print(panel)


def show_category_tree(categories: list[dict], max_depth: int = 2, current_depth: int = 0, prefix: str = ""):
    """Показать дерево категорий"""
    for i, cat in enumerate(categories):
        is_last = i == len(categories) - 1
        connector = "└── " if is_last else "├── "
        extension = "    " if is_last else "│   "
        
        count = cat.get('goods_count', 0)
        count_str = f"[dim]({count} товаров)[/dim]" if count > 0 else ""
        
        console.print(f"{prefix}{connector}[cyan]{cat['title']}[/cyan] {count_str}")
        
        if current_depth < max_depth and cat.get('children'):
            show_category_tree(
                cat['children'], 
                max_depth, 
                current_depth + 1, 
                prefix + extension
            )


def format_time(seconds: float) -> str:
    """Форматирование времени"""
    if seconds < 60:
        return f"{seconds:.1f}с"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}м {secs}с"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}ч {minutes}м"


def format_number(n: int) -> str:
    """Форматирование большых чисел"""
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    elif n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)


class LiveStats:
    """Живая статистика в консоли"""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.products_scraped = 0
        self.products_failed = 0
        self.categories_done = 0
        self.total_categories = 0
        self.total_products = 0
        self.current_category = ""
        self.requests_made = 0
        self.last_proxy = ""
        
    def get_table(self) -> Table:
        elapsed = (datetime.now() - self.start_time).total_seconds()
        rate = self.products_scraped / elapsed if elapsed > 0 else 0
        
        table = Table(show_header=False, box=None, expand=True)
        table.add_column("", width=25)
        table.add_column("", width=15)
        table.add_column("", width=25)
        table.add_column("", width=15)
        
        table.add_row(
            "[cyan]⏱️  Время:", format_time(elapsed),
            "[cyan]📦 Товаров:", f"{self.products_scraped}/{self.total_products}"
        )
        table.add_row(
            "[cyan]📁 Категорий:", f"{self.categories_done}/{self.total_categories}",
            "[cyan]⚡ Скорость:", f"{rate:.1f}/сек"
        )
        table.add_row(
            "[cyan]🌐 Запросов:", str(self.requests_made),
            "[cyan]❌ Ошибок:", str(self.products_failed)
        )
        if self.current_category:
            table.add_row(
                "[cyan]📂 Текущая:", self.current_category[:30] + "..." if len(self.current_category) > 30 else self.current_category,
                "", ""
            )
        
        return table
    
    def get_panel(self) -> Panel:
        return Panel(
            self.get_table(),
            title="[bold blue]📈 Статистика парсинга[/bold blue]",
            border_style="blue"
        )

