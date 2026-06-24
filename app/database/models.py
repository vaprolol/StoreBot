from dataclasses import dataclass, field, asdict
from typing import List, Optional
from datetime import datetime


@dataclass
class Category:
    """Product category."""

    id: str
    name: str
    emoji: str = "📦"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Category":
        return cls(**data)


@dataclass
class Product:
    """Product card."""

    id: str
    category_id: str
    title: str
    description: str
    price: float
    photo_url: Optional[str] = None
    photo_file_id: Optional[str] = None  # Telegram file_id after first send

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Product":
        return cls(**data)

    @property
    def formatted_price(self) -> str:
        return f"{self.price:,.0f}₽".replace(",", " ")


@dataclass
class CartItem:
    """Single item in a user's cart."""

    product_id: str
    quantity: int = 1

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CartItem":
        return cls(**data)


@dataclass
class Cart:
    """User's shopping cart."""

    user_id: int
    items: List[CartItem] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"user_id": self.user_id, "items": [i.to_dict() for i in self.items]}

    @classmethod
    def from_dict(cls, data: dict) -> "Cart":
        return cls(
            user_id=data["user_id"],
            items=[CartItem.from_dict(i) for i in data.get("items", [])],
        )


@dataclass
class Order:
    """Completed order."""

    id: str
    user_id: int
    contact_phone: Optional[str] = None
    contact_name: Optional[str] = None
    items: List[CartItem] = field(default_factory=list)
    total: float = 0.0
    status: str = "new"  # new | confirmed | completed | cancelled
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "contact_phone": self.contact_phone,
            "contact_name": self.contact_name,
            "items": [i.to_dict() for i in self.items],
            "total": self.total,
            "status": self.status,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Order":
        return cls(
            id=data["id"],
            user_id=data["user_id"],
            contact_phone=data.get("contact_phone"),
            contact_name=data.get("contact_name"),
            items=[CartItem.from_dict(i) for i in data.get("items", [])],
            total=data.get("total", 0.0),
            status=data.get("status", "new"),
            created_at=data.get("created_at", datetime.now().isoformat()),
        )


@dataclass
class Review:
    """Product review from a customer."""

    id: str
    product_id: str
    user_id: int
    rating: int  # 1-5
    text: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Review":
        return cls(**data)


@dataclass
class PromoCode:
    """Discount / promo code."""

    id: str
    code: str  # uppercase, e.g. "SAVE20"
    type: str  # "percent" or "fixed"
    value: float  # 20 for 20%, 500 for 500₽
    min_sum: float = 0.0
    max_uses: int = 0  # 0 = unlimited
    used_count: int = 0
    expires_at: Optional[str] = None  # ISO date string
    is_active: bool = True

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "PromoCode":
        return cls(**data)
