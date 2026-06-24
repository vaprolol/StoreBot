import json
import os
import uuid
from datetime import datetime
from typing import List, Optional, Tuple

from app.database.base import StorageBase
from app.database.models import Category, Product, Cart, CartItem, Order, Review, PromoCode
from config import config


class JsonStorage(StorageBase):
    """JSON-file based storage.

    Data is persisted to disk as human-readable JSON files.
    Thread-safe for single-process bots. For multi-worker deployments,
    swap to the SQLite / Postgres implementation.
    """

    def __init__(self) -> None:
        self._products_file = config.products_file
        self._categories_file = config.categories_file
        self._orders_dir = config.orders_dir
        self._carts: dict[int, Cart] = {}  # in-memory cart store

        os.makedirs(self._orders_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _read_json(self, path: str) -> list:
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def _write_json(self, path: str, data: list) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    async def get_categories(self) -> List[Category]:
        raw = self._read_json(self._categories_file)
        return [Category.from_dict(item) for item in raw]

    async def get_category(self, category_id: str) -> Optional[Category]:
        for cat in await self.get_categories():
            if cat.id == category_id:
                return cat
        return None

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    async def get_products(self, category_id: str) -> List[Product]:
        raw = self._read_json(self._products_file)
        return [
            Product.from_dict(item)
            for item in raw
            if item.get("category_id") == category_id
        ]

    async def get_product(self, product_id: str) -> Optional[Product]:
        raw = self._read_json(self._products_file)
        for item in raw:
            if item.get("id") == product_id:
                return Product.from_dict(item)
        return None

    async def add_product(self, product: Product) -> None:
        raw = self._read_json(self._products_file)
        raw.append(product.to_dict())
        self._write_json(self._products_file, raw)

    async def delete_product(self, product_id: str) -> bool:
        raw = self._read_json(self._products_file)
        new_raw = [item for item in raw if item.get("id") != product_id]
        if len(new_raw) == len(raw):
            return False
        self._write_json(self._products_file, new_raw)
        return True

    async def update_product_price(self, product_id: str, new_price: float) -> bool:
        raw = self._read_json(self._products_file)
        for item in raw:
            if item.get("id") == product_id:
                item["price"] = new_price
                self._write_json(self._products_file, raw)
                return True
        return False

    async def update_product_photo(self, product_id: str, file_id: str) -> bool:
        raw = self._read_json(self._products_file)
        for item in raw:
            if item.get("id") == product_id:
                item["photo_file_id"] = file_id
                self._write_json(self._products_file, raw)
                return True
        return False

    # ------------------------------------------------------------------
    # Cart (in-memory with optional persistence)
    # ------------------------------------------------------------------

    async def get_cart(self, user_id: int) -> Cart:
        return self._carts.get(user_id, Cart(user_id=user_id))

    async def save_cart(self, cart: Cart) -> None:
        self._carts[cart.user_id] = cart

    # ------------------------------------------------------------------
    # Orders
    # ------------------------------------------------------------------

    async def create_order(self, order: Order) -> None:
        filepath = os.path.join(self._orders_dir, f"{order.id}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(order.to_dict(), f, ensure_ascii=False, indent=2)

    async def get_orders(self, limit: int = 20) -> List[Order]:
        files = sorted(
            [f for f in os.listdir(self._orders_dir) if f.endswith(".json")],
            reverse=True,
        )[:limit]
        orders = []
        for filename in files:
            filepath = os.path.join(self._orders_dir, filename)
            with open(filepath, encoding="utf-8") as f:
                orders.append(Order.from_dict(json.load(f)))
        return orders

    async def get_user_orders(self, user_id: int) -> List[Order]:
        all_orders = await self.get_orders(limit=100)
        return [o for o in all_orders if o.user_id == user_id]

    async def get_all_products(self) -> List[Product]:
        raw = self._read_json(self._products_file)
        return [Product.from_dict(item) for item in raw]

    async def update_order_status(self, order_id: str, status: str) -> bool:
        # JSON orders are individual files — not easily updateable inline
        return False

    async def add_review(self, review: Review) -> None:
        pass  # Reviews not persisted in JSON mode

    async def get_product_reviews(self, product_id: str) -> List[Review]:
        return []

    async def get_product_rating(self, product_id: str) -> Tuple[float, int]:
        return (0.0, 0)

    async def get_all_reviews(self, limit: int = 20) -> List[Review]:
        return []

    async def create_promo(self, promo: PromoCode) -> None:
        pass

    async def get_promo_by_code(self, code: str) -> Optional[PromoCode]:
        return None

    async def get_all_promos(self) -> List[PromoCode]:
        return []

    async def use_promo(self, promo_id: str) -> bool:
        return False

    async def delete_promo(self, promo_id: str) -> bool:
        return False

    async def toggle_promo(self, promo_id: str) -> bool:
        return False

    async def get_stats(self) -> dict:
        return {
            "total_orders": 0,
            "total_revenue": 0.0,
            "avg_order": 0.0,
            "orders_by_status": {},
            "top_products": [],
        }

    async def get_top_products(self, limit: int = 5) -> List[dict]:
        return []
