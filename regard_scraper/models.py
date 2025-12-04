"""Модели данных для парсера Regard.ru"""

from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field
from decimal import Decimal


class CategoryInfo(BaseModel):
    """Категория товаров"""
    id: int
    title: str
    full_title: Optional[str] = None
    parent_id: Optional[int] = None
    seo_url: Optional[str] = None
    popularity: int = 0
    goods_count: int = 0
    photo_url: Optional[str] = None
    children: list["CategoryInfo"] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class ProductPhoto(BaseModel):
    """Фотография товара"""
    url: str
    is_main: bool = False


class ProductBadge(BaseModel):
    """Бейдж товара (Хит, Новинка и т.д.)"""
    text: str
    type: str
    background_color: Optional[str] = None
    text_color: Optional[str] = None


class ProductDelivery(BaseModel):
    """Информация о доставке"""
    company: str
    price: Optional[int] = None
    days_min: Optional[int] = None
    days_max: Optional[int] = None
    is_free: bool = False


class ProductSpecification(BaseModel):
    """Характеристика товара"""
    name: str
    value: str
    unit: Optional[str] = None


class Product(BaseModel):
    """Полная модель товара"""
    # Основные данные
    id: int
    title: str
    full_title: Optional[str] = None
    vendor: Optional[str] = None
    vendor_id: Optional[int] = None
    vendor_code: Optional[str] = None
    vendor_url: Optional[str] = None
    
    # Цены
    price: int
    price_old: Optional[int] = None
    discounted_price: Optional[int] = None
    bonus: int = 0
    
    # Категория
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    
    # Медиа
    photos: list[str] = Field(default_factory=list)
    main_photo: Optional[str] = None
    
    # Описания
    brief: Optional[str] = None
    description: Optional[str] = None
    
    # Размеры и вес
    width: Optional[float] = None
    height: Optional[float] = None
    depth: Optional[float] = None
    mass: Optional[float] = None
    
    # Рейтинг
    reviews_count: int = 0
    reviews_stars: float = 0.0
    popularity: int = 0
    
    # Наличие
    in_stock: bool = True
    preorder: bool = False
    max_delivery_days: Optional[int] = None  # API иногда возвращает null
    
    # Бейджи
    badges: list[ProductBadge] = Field(default_factory=list)
    
    # Характеристики
    specifications: list[ProductSpecification] = Field(default_factory=list)
    
    # SEO
    seo_url: Optional[str] = None
    alternative_pn: list[str] = Field(default_factory=list)
    
    # Модификации
    modifications: dict = Field(default_factory=dict)
    
    # URL
    url: Optional[str] = None
    
    # Метаданные
    scraped_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True
    
    def to_dict(self) -> dict:
        """Преобразование в словарь"""
        data = self.model_dump()
        data['scraped_at'] = self.scraped_at.isoformat()
        return data


class ScrapingStats(BaseModel):
    """Статистика парсинга"""
    total_categories: int = 0
    scraped_categories: int = 0
    total_products: int = 0
    scraped_products: int = 0
    failed_products: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    errors: list[str] = Field(default_factory=list)
    
    @property
    def duration_seconds(self) -> float:
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0
    
    @property
    def products_per_second(self) -> float:
        if self.duration_seconds > 0:
            return self.scraped_products / self.duration_seconds
        return 0.0

