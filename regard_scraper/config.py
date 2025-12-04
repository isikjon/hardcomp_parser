"""Конфигурация парсера Regard.ru"""

from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
import random


@dataclass
class ProxyConfig:
    """Настройки прокси"""
    file_path: Optional[Path] = None
    rotate_every: int = 50  # Менять прокси каждые N запросов
    timeout: int = 30
    
    def load_proxies(self) -> list[dict]:
        """Загрузка прокси из файла формата ip:port:login:password"""
        if not self.file_path or not self.file_path.exists():
            return []
        
        proxies = []
        with open(self.file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(':')
                if len(parts) >= 4:
                    ip, port, login, password = parts[0], parts[1], parts[2], parts[3]
                    proxy = {
                        'http': f'http://{login}:{password}@{ip}:{port}',
                        'https': f'http://{login}:{password}@{ip}:{port}',
                    }
                    proxies.append(proxy)
                elif len(parts) == 2:
                    ip, port = parts[0], parts[1]
                    proxy = {
                        'http': f'http://{ip}:{port}',
                        'https': f'http://{ip}:{port}',
                    }
                    proxies.append(proxy)
        return proxies


@dataclass
class ScraperConfig:
    """Главная конфигурация"""
    # Пути
    output_dir: Path = field(default_factory=lambda: Path("catalog_data/regard"))
    proxy_file: Optional[Path] = None
    
    # API
    base_url: str = "https://www.regard.ru"
    api_base: str = "https://www.regard.ru/api/site"
    
    # Лимиты
    concurrent_requests: int = 20  # Параллельных запросов
    batch_size: int = 100  # Товаров за один запрос к API
    max_retries: int = 3
    retry_delay: float = 2.0
    
    # Задержки (в секундах)
    min_delay: float = 0.1
    max_delay: float = 0.5
    
    # Режимы
    headless: bool = True
    use_proxies: bool = True
    save_images: bool = False
    
    # User-Agent пул
    user_agents: list[str] = field(default_factory=lambda: [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    ])
    
    def get_random_user_agent(self) -> str:
        return random.choice(self.user_agents)
    
    def get_headers(self) -> dict:
        return {
            "User-Agent": self.get_random_user_agent(),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Content-Type": "application/json",
            "Origin": self.base_url,
            "Referer": f"{self.base_url}/catalog/all",
            "Cache-Control": "no-cache",
            "Sec-Ch-Ua": '"Chromium";v="131", "Google Chrome";v="131", "Not_A Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        }

