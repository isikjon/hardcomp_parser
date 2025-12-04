<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Async-httpx-green?style=for-the-badge" alt="Async">
  <img src="https://img.shields.io/badge/Browser-Playwright-orange?style=for-the-badge&logo=playwright" alt="Playwright">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="License">
</p>

<h1 align="center">🖥️ HardComp Scraper</h1>

<p align="center">
  <b>Универсальный парсер интернет-магазинов электроники</b><br>
  <sub>Regard.ru • Store77.net</sub>
</p>

---

## ✨ Возможности

| Парсер | Описание | Товаров | Метод |
|--------|----------|---------|-------|
| **Regard.ru** | Компьютеры, комплектующие, электроника | 90,000+ | Async API |
| **Store77.net** | Смартфоны и мобильные устройства | 500+ | Browser (Playwright) |

### 🔥 Ключевые фичи

- ⚡ **Высокая скорость** — до 100 товаров/сек с прокси
- 🔄 **Ротация прокси** — автоматическая смена для обхода лимитов
- 💾 **Realtime сохранение** — каждый товар сохраняется мгновенно
- 📊 **Красивый CLI** — прогресс-бары и статистика через Rich
- 📁 **Иерархическая структура** — папки повторяют каталог магазина
- 📤 **Экспорт** — JSON, CSV, XLSX

---

## 🚀 Быстрый старт

### Установка

```bash
# Клонируем репозиторий
git clone https://github.com/yourusername/hardcomp-scraper.git
cd hardcomp-scraper

# Устанавливаем зависимости
pip install -e .

# Для Store77 (браузерный парсинг)
playwright install chromium
```

### Запуск

```bash
# Парсинг всего каталога Regard.ru (~90K товаров)
python -m regard_scraper all

# С прокси для максимальной скорости
python -m regard_scraper all --proxies proxies.txt --concurrent 50

# Тестовый запуск (3 категории)
python -m regard_scraper all --limit 3
```

---

## 📦 Regard.ru Scraper

### Команды

```bash
# Парсинг всего каталога
python -m regard_scraper all

# Парсинг одной категории
python -m regard_scraper category 1001  # Процессоры
python -m regard_scraper category 1015  # SSD накопители
python -m regard_scraper category 1013  # Видеокарты

# Список категорий
python -m regard_scraper categories
python -m regard_scraper categories --full  # С подкатегориями

# Парсинг по ID товаров
python -m regard_scraper products 687385,73872,226823

# Экспорт в CSV/XLSX
python -m regard_scraper export ./data --format csv
python -m regard_scraper export ./data --format xlsx -o products.xlsx

# Тест подключения
python -m regard_scraper test
```

### Параметры

| Параметр | По умолчанию | Описание |
|----------|--------------|----------|
| `--output, -o` | `catalog_data/regard` | Папка для сохранения |
| `--proxies, -p` | — | Файл с прокси |
| `--concurrent, -c` | 20 | Параллельных запросов |
| `--batch, -b` | 100 | Товаров за один запрос |
| `--limit, -l` | — | Лимит категорий (для теста) |

### Формат данных

```json
{
  "id": 73872,
  "title": "AMD Ryzen 7 7800X3D OEM",
  "vendor": "AMD",
  "vendor_code": "100-000000910",
  "price": 36990,
  "price_old": null,
  "bonus": 185,
  "category_id": 1001,
  "category_name": "Процессоры",
  "photos": ["https://www.regard.ru/..."],
  "brief": "AM5, 8-ядерный, 4200 МГц...",
  "reviews_count": 39,
  "reviews_stars": 4.9,
  "in_stock": true,
  "url": "https://www.regard.ru/product/73872/...",
  "scraped_at": "2025-12-03T20:00:00"
}
```

---

## 📱 Store77 Scraper

### Команды

```bash
# Парсинг телефонов из JSON файла
python -m store77_scraper scrape phones.json

# С видимым браузером (для отладки)
python -m store77_scraper scrape phones.json --no-headless

# Повтор неудачных URL
python -m store77_scraper retry

# Статус парсинга
python -m store77_scraper status

# Тест одного URL
python -m store77_scraper test "https://store77.net/telefony/..."
```

### Формат данных

```json
{
  "name": "Телефон Apple iPhone 16 Pro Max 256Gb",
  "url": "https://store77.net/...",
  "product_code": "123456",
  "price": 112980,
  "brand": "Apple",
  "current_config": {
    "storage": "256 GB",
    "ram": null,
    "color": "Black Titanium"
  },
  "available_options": {
    "storage": ["256 GB", "512 GB", "1 TB"],
    "colors": ["#1C1C1E", "#F5F5F0"]
  },
  "delivery": {"price": 590, "time": "Завтра"},
  "pickup": {"available": true, "time": "Сегодня"},
  "specifications": {...},
  "scraped_at": "2025-12-01T16:30:00"
}
```

---

## 🛠️ Утилиты

В папке `tools/` находятся вспомогательные скрипты:

| Скрипт | Описание |
|--------|----------|
| `check_data.py` | Проверка полноты парсинга |
| `check_subcats.py` | Проверка подкатегорий |
| `fast_rescrape.py` | Быстрый повторный парсинг |
| `rescrape_missing.py` | Допарсивание недостающих товаров |

---

## 📁 Структура проекта

```
hardcomp-scraper/
├── README.md
├── pyproject.toml
├── .gitignore
│
├── regard_scraper/          # 🏪 Парсер Regard.ru
│   ├── __init__.py
│   ├── __main__.py
│   ├── main.py              # CLI интерфейс
│   ├── scraper.py           # Основная логика
│   ├── api_client.py        # HTTP клиент
│   ├── models.py            # Pydantic модели
│   ├── config.py            # Конфигурация
│   ├── logger.py            # Логирование
│   ├── exporter.py          # Экспорт данных
│   └── checker.py           # Проверка данных
│
├── store77_scraper/         # 📱 Парсер Store77
│   ├── __init__.py
│   ├── main.py              # CLI интерфейс
│   ├── scraper.py           # Browser-based парсинг
│   └── models.py            # Модели данных
│
└── tools/                   # 🔧 Утилиты
    ├── check_data.py
    ├── check_subcats.py
    ├── fast_rescrape.py
    └── rescrape_missing.py
```

---

## 🔄 Формат прокси

Файл с прокси (по одному на строку):

```
# С авторизацией
217.29.63.240:12855:username:password

# Без авторизации
192.168.1.1:8080
```

---

## 📊 Производительность

| Режим | Скорость | Время для 90K товаров |
|-------|----------|----------------------|
| Без прокси | ~20-30 товаров/сек | ~60 минут |
| С прокси (20 concurrent) | ~50-100 товаров/сек | ~15-30 минут |

---

## ⚠️ Disclaimer

- Используйте данные только в личных/исследовательских целях
- Соблюдайте rate limits и не злоупотребляйте запросами
- Автор не несёт ответственности за использование парсера

---

## 📝 Лицензия

MIT License — делайте что хотите, но на свой страх и риск.

---

<p align="center">
  <sub>Made with ❤️ and ☕</sub>
</p>

# hardcomp_parser
