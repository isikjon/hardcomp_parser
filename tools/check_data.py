#!/usr/bin/env python
"""Быстрый чекер данных"""

import json
from pathlib import Path
from collections import defaultdict

# Путь к спарсенным данным
DATA_DIR = Path(r"C:\Users\webse\Desktop\hardcomp\catalog_data_full")

# Ожидаемое количество товаров по категориям (актуально на 04.12.2025)
EXPECTED = {
    "Комплектующие_для_ПК": 9672,
    "Периферия": 6193,
    "Сетевое_оборудование": 14364,
    "Оргтехника": 22028,
    "Накопители_данных": 2340,
    "Компьютеры_и_ноутбуки": 2729,
    "Кабели_и_переходники": 5165,
    "Серверное_оборудование": 2651,
    "Электроника": 6223,
    "Средства_связи": 1418,
    "Бытовая_техника": 6737,
    "Инструменты_и_электротовары": 9560,
    "Игровые_приставки,_настольные_игры,_сувениры": 2390,
    "Уценённый_товар": 104,
    "Канцтовары": 908,
}

def count_json_files(directory: Path) -> int:
    """Подсчёт JSON файлов (исключая _category_info.json)"""
    if not directory.exists():
        return 0
    
    count = 0
    for f in directory.rglob("*.json"):
        if not f.name.startswith("_"):
            count += 1
    return count


def main():
    print("\n" + "="*70)
    print("🔍 ПРОВЕРКА ПОЛНОТЫ ПАРСИНГА")
    print("="*70)
    print(f"\n📁 Папка данных: {DATA_DIR}")
    
    if not DATA_DIR.exists():
        print(f"\n❌ Папка не существует: {DATA_DIR}")
        return
    
    total_expected = 0
    total_scraped = 0
    missing_cats = []
    
    print(f"\n{'Категория':<50} {'Ожид.':>8} {'Спарс.':>8} {'Разница':>10} {'Статус':>8}")
    print("-"*90)
    
    for cat_name, expected_count in sorted(EXPECTED.items()):
        cat_dir = DATA_DIR / cat_name
        scraped_count = count_json_files(cat_dir)
        
        diff = expected_count - scraped_count
        total_expected += expected_count
        total_scraped += scraped_count
        
        # Статус
        if diff <= 0:
            status = "✓ OK"
            diff_str = f"+{abs(diff)}" if diff < 0 else "0"
        elif diff < expected_count * 0.05:
            status = "~ OK"
            diff_str = f"-{diff}"
        else:
            status = "✗ МАЛО"
            diff_str = f"-{diff}"
            missing_cats.append((cat_name, diff))
        
        # Укорачиваем имя если нужно
        short_name = cat_name[:48].replace("_", " ")
        
        print(f"{short_name:<50} {expected_count:>8,} {scraped_count:>8,} {diff_str:>10} {status:>8}")
    
    print("-"*90)
    total_diff = total_expected - total_scraped
    print(f"{'ИТОГО':<50} {total_expected:>8,} {total_scraped:>8,} {f'-{total_diff}':>10}")
    
    print("\n" + "="*70)
    
    if total_diff > 0:
        print(f"\n⚠️  НЕДОСТАЁТ: {total_diff:,} товаров ({total_diff/total_expected*100:.1f}%)")
        print(f"✓  СПАРСЕНО: {total_scraped:,} товаров ({total_scraped/total_expected*100:.1f}%)")
        
        if missing_cats:
            print(f"\n📋 Категории с недостачей:")
            for cat, diff in sorted(missing_cats, key=lambda x: -x[1]):
                print(f"   • {cat.replace('_', ' ')}: -{diff:,}")
    else:
        print(f"\n✅ ВСЕ ТОВАРЫ СПАРСЕНЫ! ({total_scraped:,})")
    
    print()


if __name__ == "__main__":
    main()

