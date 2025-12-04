from datetime import datetime
from decimal import Decimal
from typing import Optional, Any
from pydantic import BaseModel, Field, HttpUrl, field_validator


class PhoneSpecs(BaseModel):
    general: dict[str, str] = Field(default_factory=dict)
    screen: dict[str, str] = Field(default_factory=dict)
    multimedia: dict[str, str] = Field(default_factory=dict)
    connectivity: dict[str, str] = Field(default_factory=dict)
    memory_processor: dict[str, str] = Field(default_factory=dict)
    battery: dict[str, str] = Field(default_factory=dict)
    other_features: dict[str, str] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)


class ProductVariant(BaseModel):
    storage: Optional[str] = None
    ram: Optional[str] = None
    color: Optional[str] = None
    color_hex: Optional[str] = None
    price: Optional[Decimal] = None
    url: Optional[str] = None
    is_current: bool = False

    @field_validator("price", mode="before")
    @classmethod
    def parse_price(cls, v):
        if v is None:
            return None
        if isinstance(v, (int, float, Decimal)):
            return Decimal(str(v))
        price_str = str(v).replace(" ", "").replace("—", "").replace("₽", "").replace("рублей", "").replace("руб.", "").replace("руб", "").replace("P", "").replace("р", "").strip()
        if not price_str:
            return None
        try:
            return Decimal(price_str)
        except:
            return None


class Phone(BaseModel):
    name: str = Field(..., min_length=1)
    url: HttpUrl
    product_code: Optional[str] = None
    price: Decimal = Field(..., ge=0)
    old_price: Optional[Decimal] = None
    image_url: Optional[HttpUrl] = None
    images: list[str] = Field(default_factory=list)
    brand: Optional[str] = None
    model: Optional[str] = None
    storage: Optional[str] = None
    ram: Optional[str] = None
    color: Optional[str] = None
    color_hex: Optional[str] = None
    variants: list[ProductVariant] = Field(default_factory=list)
    available_storage: list[str] = Field(default_factory=list)
    available_ram: list[str] = Field(default_factory=list)
    available_colors: list[dict] = Field(default_factory=list)
    delivery_price: Optional[Decimal] = None
    delivery_time: Optional[str] = None
    delivery_same_day_price: Optional[Decimal] = None
    pickup_available: bool = False
    pickup_time: Optional[str] = None
    pickup_location: Optional[str] = None
    cashback: Optional[Decimal] = None
    installment_price: Optional[Decimal] = None
    installment_months: Optional[int] = None
    warranty: Optional[str] = None
    warranty_plus_price: Optional[Decimal] = None
    warranty_plus_months: Optional[int] = None
    service_life: Optional[str] = None
    country: Optional[str] = None
    description: Optional[str] = None
    specs: PhoneSpecs = Field(default_factory=PhoneSpecs)
    in_stock: bool = True
    tags: list[str] = Field(default_factory=list)
    scraped_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("price", "old_price", "delivery_price", "cashback", "installment_price", "delivery_same_day_price", "warranty_plus_price", mode="before")
    @classmethod
    def parse_price(cls, v):
        if v is None:
            return None
        if isinstance(v, (int, float, Decimal)):
            return Decimal(str(v))
        price_str = str(v).replace(" ", "").replace("—", "").replace("₽", "").replace("рублей", "").replace("руб.", "").replace("руб", "").replace("P", "").replace("р", "").strip()
        if not price_str:
            return None
        try:
            return Decimal(price_str)
        except:
            return None

    @field_validator("installment_months", "warranty_plus_months", mode="before")
    @classmethod
    def parse_months(cls, v):
        if v is None:
            return None
        if isinstance(v, int):
            return v
        try:
            return int(str(v).strip())
        except ValueError:
            return None

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v):
        return " ".join(str(v).split())


class ScrapingResult(BaseModel):
    total_phones: int = 0
    scraped_phones: int = 0
    failed_urls: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
    phones: list[Phone] = Field(default_factory=list)

    @property
    def success_rate(self) -> float:
        if self.total_phones == 0:
            return 0.0
        return (self.scraped_phones / self.total_phones) * 100


class ScrapingConfig(BaseModel):
    base_url: str = "https://store77.net"
    category_path: str = "/telefony/"
    page_timeout_ms: int = 30000
    retry_attempts: int = 3
    headless: bool = True
    delay_between_requests: float = 0.5
    parse_variants: bool = True
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
