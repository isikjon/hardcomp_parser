# 🚀 Regard.ru Universal Scraper

Быстрый асинхронный парсер для сайта Regard.ru с поддержкой **90,000+ товаров**.

## ✨ Возможности

- 🔥 **Асинхронный парсинг** - до 50 запросов параллельно
- 🔄 **Ротация прокси** - автоматическая смена прокси
- 📊 **Красивое логирование** - прогресс-бары и статистика в реальном времени
- 💾 **Иерархическое сохранение** - структура папок повторяет каталог
- 📤 **Экспорт** - JSON, CSV, XLSX
- 🛡️ **Устойчивость** - retry механизм, обработка ошибок
- ⚡ **Высокая скорость** - до 50-100 товаров в секунду

## 📦 Установка

```bash
cd scraper
pip install -e .

# Или с dev зависимостями
pip install -e ".[dev]"
```

## 🚀 Быстрый старт

### Парсинг всего каталога

```bash
# Полный парсинг (~90K товаров, ~30-60 минут)
python -m regard_scraper all

# С прокси для максимальной скорости
python -m regard_scraper all --proxies ../proxies_2025-12-01.txt --concurrent 50

# Тестовый запуск (10 категорий)
python -m regard_scraper all --limit 10
```

### Парсинг одной категории

```bash
# Процессоры
python -m regard_scraper category 1001

# SSD накопители
python -m regard_scraper category 1015

# Видеокарты
python -m regard_scraper category 1013
```

### Парсинг конкретных товаров

```bash
python -m regard_scraper products 687385,73872,226823
```

### Просмотр категорий

```bash
python -m regard_scraper categories

# Сохранить в файл
python -m regard_scraper categories --output categories.json
```

### Экспорт данных

```bash
# В CSV
python -m regard_scraper export catalog_data/regard --format csv

# В Excel
python -m regard_scraper export catalog_data/regard --format xlsx -o products.xlsx

# В JSON (один файл)
python -m regard_scraper export catalog_data/regard --format json
```

### Тест подключения

```bash
python -m regard_scraper test

# С прокси
python -m regard_scraper test --proxies proxies.txt
```

## 📁 Структура выходных данных

```
catalog_data/regard/
├── categories.json              # Все категории
├── Комплектующие_для_ПК/
│   ├── Процессоры/
│   │   ├── _category_info.json  # Метаданные категории
│   │   ├── _all_products.json   # Все товары категории
│   │   ├── 73872_processor-amd-ryzen-7-7800x3d-oem.json
│   │   └── ...
│   ├── Видеокарты/
│   │   └── ...
│   └── ...
├── Периферия/
│   └── ...
└── ...
```

## 📋 Формат данных товара

```json
{
  "id": 73872,
  "title": "AMD Ryzen 7 7800X3D OEM",
  "full_title": "Процессор AMD Ryzen 7 7800X3D OEM",
  "vendor": "AMD",
  "vendor_code": "100-000000910",
  "price": 36990,
  "price_old": null,
  "bonus": 185,
  "category_id": 1001,
  "category_name": "Процессоры",
  "photos": [
    "https://www.regard.ru/api/site/cacheimg/goods/5967916/800"
  ],
  "brief": "AM5, 8-ядерный, 4200 МГц...",
  "description": "Полное описание...",
  "reviews_count": 39,
  "reviews_stars": 4.9,
  "in_stock": true,
  "url": "https://www.regard.ru/product/73872/processor-amd-ryzen-7-7800x3d-oem",
  "scraped_at": "2025-12-03T20:00:00.000000"
}
```

## ⚙️ Параметры конфигурации

| Параметр | По умолчанию | Описание |
|----------|--------------|----------|
| `--output, -o` | `catalog_data/regard` | Папка для сохранения |
| `--proxies, -p` | - | Файл с прокси |
| `--concurrent, -c` | 20 | Параллельных запросов |
| `--batch, -b` | 100 | Товаров за один запрос API |
| `--limit, -l` | - | Лимит категорий (для теста) |

## 🔄 Формат прокси

Файл с прокси должен содержать по одному прокси на строку:

```
# С авторизацией
217.29.63.240:12855:username:password

# Без авторизации
192.168.1.1:8080
```

## 🛠️ API Endpoints

Парсер использует внутренний API Regard.ru:

- `POST /api/site/catalog/mobile` - Категории каталога
- `POST /api/site/goods/list` - Список товаров
- `GET /api/site/categories/{id}` - Информация о категории
- `POST /api/site/goods/categories` - Дерево категорий

## 📊 Производительность

| Режим | Скорость | Время для 90K товаров |
|-------|----------|----------------------|
| Без прокси | ~20-30 товаров/сек | ~60 минут |
| С прокси | ~50-100 товаров/сек | ~15-30 минут |

## ⚠️ Важно

- Соблюдайте rate limits (используйте задержки)
- Не злоупотребляйте количеством запросов
- Используйте данные только в личных целях
- Прокси ускоряют парсинг и снижают риск блокировки

## 📝 Лицензия

MIT License

