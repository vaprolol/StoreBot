from abc import ABC, abstractmethod
from typing import List, Optional, Tuple

from app.database.models import Category, Product, Cart, Order, Review, PromoCode


class StorageBase(ABC):
    """Abstract storage interface.

    Swap implementations (JSON → SQLite → PostgreSQL) without changing handlers.
    """

    # --- Categories ---

    @abstractmethod
    async def get_categories(self) -> List[Category]:
        ...

    @abstractmethod
    async def get_category(self, category_id: str) -> Optional[Category]:
        ...

    # --- Products ---

    @abstractmethod
    async def get_products(self, category_id: str) -> List[Product]:
        """Get all products in a category."""
        ...

    @abstractmethod
    async def get_product(self, product_id: str) -> Optional[Product]:
        ...

    @abstractmethod
    async def get_all_products(self) -> List[Product]:
        """Get every product across all categories."""
        ...

    @abstractmethod
    async def add_product(self, product: Product) -> None:
        ...

    @abstractmethod
    async def delete_product(self, product_id: str) -> bool:
        ...

    @abstractmethod
    async def update_product_price(self, product_id: str, new_price: float) -> bool:
        ...

    @abstractmethod
    async def update_product_photo(self, product_id: str, file_id: str) -> bool:
        """Save Telegram photo file_id after sending."""
        ...

    # --- Cart ---

    @abstractmethod
    async def get_cart(self, user_id: int) -> Cart:
        ...

    @abstractmethod
    async def save_cart(self, cart: Cart) -> None:
        ...

    # --- Orders ---

    @abstractmethod
    async def create_order(self, order: Order) -> None:
        ...

    @abstractmethod
    async def get_orders(self, limit: int = 20) -> List[Order]:
        ...

    @abstractmethod
    async def get_user_orders(self, user_id: int) -> List[Order]:
        ...

    @abstractmethod
    async def update_order_status(self, order_id: str, status: str) -> bool:
        ...

    # --- Reviews ---

    @abstractmethod
    async def add_review(self, review: Review) -> None:
        ...

    @abstractmethod
    async def get_product_reviews(self, product_id: str) -> List[Review]:
        ...

    @abstractmethod
    async def get_product_rating(self, product_id: str) -> Tuple[float, int]:
        """Return (average_rating, total_reviews_count)."""
        ...

    @abstractmethod
    async def get_all_reviews(self, limit: int = 20) -> List[Review]:
        ...

    # --- Promo Codes ---

    @abstractmethod
    async def create_promo(self, promo: PromoCode) -> None:
        ...

    @abstractmethod
    async def get_promo_by_code(self, code: str) -> Optional[PromoCode]:
        ...

    @abstractmethod
    async def get_all_promos(self) -> List[PromoCode]:
        ...

    @abstractmethod
    async def use_promo(self, promo_id: str) -> bool:
        """Increment used_count. Returns False if max_uses reached."""
        ...

    @abstractmethod
    async def delete_promo(self, promo_id: str) -> bool:
        ...

    @abstractmethod
    async def toggle_promo(self, promo_id: str) -> bool:
        """Toggle is_active flag."""
        ...

    # --- Stats ---

    @abstractmethod
    async def get_stats(self) -> dict:
        """Return dict with: total_orders, total_revenue, avg_order,
        orders_by_status (dict), top_products (list of dicts)."""
        ...

    @abstractmethod
    async def get_top_products(self, limit: int = 5) -> List[dict]:
        """Return list of {product_id, title, count, revenue} sorted by count DESC."""
        ...
