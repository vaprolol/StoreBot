"""
SQLite-based storage implementation for the Telegram Store Bot.

Uses ``aiosqlite`` for fully async SQLite operations with auto-migration
of all required tables on first access.

Usage::

    from app.database.sqlite_storage import AiosqliteStorage

    storage = AiosqliteStorage("data/store.db")
    categories = await storage.get_categories()
"""

import json
import os
from typing import List, Optional, Tuple

import aiosqlite

from app.database.base import StorageBase
from app.database.models import (
    Cart,
    CartItem,
    Category,
    Order,
    Product,
    PromoCode,
    Review,
)

# ---------------------------------------------------------------------------
# DDL — executed once via ``_init_db``
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id    TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    emoji TEXT NOT NULL DEFAULT '📦'
);

CREATE TABLE IF NOT EXISTS products (
    id            TEXT PRIMARY KEY,
    category_id   TEXT NOT NULL,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    price         REAL NOT NULL DEFAULT 0,
    photo_url     TEXT,
    photo_file_id TEXT
);

CREATE TABLE IF NOT EXISTS carts (
    user_id    INTEGER PRIMARY KEY,
    items_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS orders (
    id            TEXT PRIMARY KEY,
    user_id       INTEGER NOT NULL,
    contact_phone TEXT,
    contact_name  TEXT,
    items_json    TEXT NOT NULL DEFAULT '[]',
    total         REAL NOT NULL DEFAULT 0,
    status        TEXT NOT NULL DEFAULT 'new',
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id         TEXT PRIMARY KEY,
    product_id TEXT NOT NULL,
    user_id    INTEGER NOT NULL,
    rating     INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
    text       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS promo_codes (
    id         TEXT PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    type       TEXT NOT NULL CHECK(type IN ('percent', 'fixed')),
    value      REAL NOT NULL,
    min_sum    REAL NOT NULL DEFAULT 0,
    max_uses   INTEGER NOT NULL DEFAULT 0,
    used_count INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT,
    is_active  INTEGER NOT NULL DEFAULT 1
);
"""


class AiosqliteStorage(StorageBase):
    """Production-ready SQLite storage adapter.

    Each public method opens a short-lived connection so it is safe to use
    across multiple coroutines. The schema is auto-created on the very
    first database access.

    Parameters
    ----------
    db_path : str
        Filesystem path to the SQLite database file.
        The parent directory is created automatically if missing.
    """

    def __init__(self, db_path: str = "data/store.db") -> None:
        self._db_path = db_path
        self._initialized = False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _ensure_db(self) -> None:
        """Create the database directory and run schema DDL once."""
        if self._initialized:
            return

        os.makedirs(os.path.dirname(self._db_path) or ".", exist_ok=True)

        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.executescript(_SCHEMA)

            # Auto-seed from JSON files if database is empty
            cur = await db.execute("SELECT COUNT(*) FROM categories")
            row = await cur.fetchone()
            if row and row[0] == 0:
                await self._seed_from_json(db)

            await db.commit()

        self._initialized = True

    async def _seed_from_json(self, db: aiosqlite.Connection) -> None:
        """Import seed data from data/*.json files into empty database."""
        categories_path = "data/categories.json"
        products_path = "data/products.json"

        # Categories
        if os.path.exists(categories_path):
            with open(categories_path, encoding="utf-8") as f:
                cats = json.load(f)
            for cat in cats:
                await db.execute(
                    "INSERT INTO categories (id, name, emoji) VALUES (?, ?, ?)",
                    (cat["id"], cat["name"], cat.get("emoji", "📦")),
                )

        # Products
        if os.path.exists(products_path):
            with open(products_path, encoding="utf-8") as f:
                prods = json.load(f)
            for p in prods:
                await db.execute(
                    """INSERT INTO products
                       (id, category_id, title, description, price, photo_url, photo_file_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        p["id"],
                        p["category_id"],
                        p["title"],
                        p.get("description", ""),
                        p["price"],
                        p.get("photo_url"),
                        p.get("photo_file_id"),
                    ),
                )

    async def _fetchone(
        self, sql: str, params: tuple = ()
    ) -> Optional[aiosqlite.Row]:
        """Execute a query and return a single row (or *None*)."""
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql, params) as cur:
                return await cur.fetchone()

    async def _fetchall(
        self, sql: str, params: tuple = ()
    ) -> List[aiosqlite.Row]:
        """Execute a query and return all rows."""
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql, params) as cur:
                rows = await cur.fetchall()
                return rows

    async def _execute(self, sql: str, params: tuple = ()) -> None:
        """Execute a write query and commit."""
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(sql, params)
            await db.commit()

    async def _execute_ret_rowcount(
        self, sql: str, params: tuple = ()
    ) -> int:
        """Execute a write query, commit, and return rowcount."""
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            cur = await db.execute(sql, params)
            await db.commit()
            return cur.rowcount

    @staticmethod
    def _row_to_cartitem_list(items_json: str) -> List[CartItem]:
        """Deserialise a JSON string into a list of CartItems."""
        return [CartItem(**i) for i in json.loads(items_json or "[]")]

    @staticmethod
    def _cartitems_to_json(items: List[CartItem]) -> str:
        """Serialise a list of CartItems to a JSON string."""
        return json.dumps(
            [{"product_id": i.product_id, "quantity": i.quantity} for i in items],
            ensure_ascii=False,
        )

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    async def get_categories(self) -> List[Category]:
        rows = await self._fetchall(
            "SELECT id, name, emoji FROM categories ORDER BY name"
        )
        return [Category(**dict(r)) for r in rows]

    async def get_category(self, category_id: str) -> Optional[Category]:
        row = await self._fetchone(
            "SELECT id, name, emoji FROM categories WHERE id = ?",
            (category_id,),
        )
        return Category(**dict(row)) if row else None

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    async def get_products(self, category_id: str) -> List[Product]:
        rows = await self._fetchall(
            "SELECT id, category_id, title, description, price, "
            "photo_url, photo_file_id FROM products WHERE category_id = ? "
            "ORDER BY title",
            (category_id,),
        )
        return [Product(**dict(r)) for r in rows]

    async def get_product(self, product_id: str) -> Optional[Product]:
        row = await self._fetchone(
            "SELECT id, category_id, title, description, price, "
            "photo_url, photo_file_id FROM products WHERE id = ?",
            (product_id,),
        )
        return Product(**dict(row)) if row else None

    async def get_all_products(self) -> List[Product]:
        rows = await self._fetchall(
            "SELECT id, category_id, title, description, price, "
            "photo_url, photo_file_id FROM products ORDER BY title"
        )
        return [Product(**dict(r)) for r in rows]

    async def add_product(self, product: Product) -> None:
        await self._execute(
            "INSERT INTO products "
            "(id, category_id, title, description, price, photo_url, photo_file_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                product.id,
                product.category_id,
                product.title,
                product.description,
                product.price,
                product.photo_url,
                product.photo_file_id,
            ),
        )

    async def delete_product(self, product_id: str) -> bool:
        rc = await self._execute_ret_rowcount(
            "DELETE FROM products WHERE id = ?", (product_id,)
        )
        return rc > 0

    async def update_product_price(
        self, product_id: str, new_price: float
    ) -> bool:
        rc = await self._execute_ret_rowcount(
            "UPDATE products SET price = ? WHERE id = ?",
            (new_price, product_id),
        )
        return rc > 0

    async def update_product_photo(
        self, product_id: str, file_id: str
    ) -> bool:
        rc = await self._execute_ret_rowcount(
            "UPDATE products SET photo_file_id = ? WHERE id = ?",
            (file_id, product_id),
        )
        return rc > 0

    # ------------------------------------------------------------------
    # Cart (JSON-serialised items in a single column)
    # ------------------------------------------------------------------

    async def get_cart(self, user_id: int) -> Cart:
        row = await self._fetchone(
            "SELECT user_id, items_json FROM carts WHERE user_id = ?",
            (user_id,),
        )
        if row is None:
            return Cart(user_id=user_id)
        items = self._row_to_cartitem_list(row["items_json"])
        return Cart(user_id=user_id, items=items)

    async def save_cart(self, cart: Cart) -> None:
        items_json = self._cartitems_to_json(cart.items)
        await self._execute(
            "INSERT INTO carts (user_id, items_json) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET items_json = excluded.items_json",
            (cart.user_id, items_json),
        )

    # ------------------------------------------------------------------
    # Orders
    # ------------------------------------------------------------------

    async def create_order(self, order: Order) -> None:
        items_json = self._cartitems_to_json(order.items)
        await self._execute(
            "INSERT INTO orders "
            "(id, user_id, contact_phone, contact_name, items_json, total, "
            " status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                order.id,
                order.user_id,
                order.contact_phone,
                order.contact_name,
                items_json,
                order.total,
                order.status,
                order.created_at,
            ),
        )

    async def get_orders(self, limit: int = 20) -> List[Order]:
        rows = await self._fetchall(
            "SELECT id, user_id, contact_phone, contact_name, items_json, "
            "total, status, created_at FROM orders "
            "ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [self._row_to_order(r) for r in rows]

    async def get_user_orders(self, user_id: int) -> List[Order]:
        rows = await self._fetchall(
            "SELECT id, user_id, contact_phone, contact_name, items_json, "
            "total, status, created_at FROM orders "
            "WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        )
        return [self._row_to_order(r) for r in rows]

    async def update_order_status(self, order_id: str, status: str) -> bool:
        rc = await self._execute_ret_rowcount(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status, order_id),
        )
        return rc > 0

    @staticmethod
    def _row_to_order(row: aiosqlite.Row) -> Order:
        data = dict(row)
        items_json = data.pop("items_json", "[]")
        data["items"] = [CartItem(**i) for i in json.loads(items_json)]
        return Order(**data)

    # ------------------------------------------------------------------
    # Reviews
    # ------------------------------------------------------------------

    async def add_review(self, review: Review) -> None:
        await self._execute(
            "INSERT INTO reviews "
            "(id, product_id, user_id, rating, text, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                review.id,
                review.product_id,
                review.user_id,
                review.rating,
                review.text,
                review.created_at,
            ),
        )

    async def get_product_reviews(self, product_id: str) -> List[Review]:
        rows = await self._fetchall(
            "SELECT id, product_id, user_id, rating, text, created_at "
            "FROM reviews WHERE product_id = ? ORDER BY created_at DESC",
            (product_id,),
        )
        return [Review(**dict(r)) for r in rows]

    async def get_product_rating(
        self, product_id: str
    ) -> Tuple[float, int]:
        row = await self._fetchone(
            "SELECT COUNT(*) AS cnt, AVG(CAST(rating AS REAL)) AS avg_rating "
            "FROM reviews WHERE product_id = ?",
            (product_id,),
        )
        if row and row["cnt"] > 0:
            return (round(row["avg_rating"], 1), row["cnt"])
        return (0.0, 0)

    async def get_all_reviews(self, limit: int = 20) -> List[Review]:
        rows = await self._fetchall(
            "SELECT id, product_id, user_id, rating, text, created_at "
            "FROM reviews ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [Review(**dict(r)) for r in rows]

    # ------------------------------------------------------------------
    # Promo Codes
    # ------------------------------------------------------------------

    async def create_promo(self, promo: PromoCode) -> None:
        await self._execute(
            "INSERT INTO promo_codes "
            "(id, code, type, value, min_sum, max_uses, used_count, "
            " expires_at, is_active) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                promo.id,
                promo.code,
                promo.type,
                promo.value,
                promo.min_sum,
                promo.max_uses,
                promo.used_count,
                promo.expires_at,
                1 if promo.is_active else 0,
            ),
        )

    async def get_promo_by_code(self, code: str) -> Optional[PromoCode]:
        row = await self._fetchone(
            "SELECT id, code, type, value, min_sum, max_uses, used_count, "
            "expires_at, is_active FROM promo_codes WHERE code = ?",
            (code.upper(),),
        )
        return self._row_to_promo(row) if row else None

    async def get_all_promos(self) -> List[PromoCode]:
        rows = await self._fetchall(
            "SELECT id, code, type, value, min_sum, max_uses, used_count, "
            "expires_at, is_active FROM promo_codes ORDER BY code"
        )
        return [self._row_to_promo(r) for r in rows]

    async def use_promo(self, promo_id: str) -> bool:
        """Increment ``used_count``.

        Returns *False* when the promo does not exist, is inactive, or
        has reached its ``max_uses`` limit.
        """
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row

            async with db.execute(
                "SELECT is_active, max_uses, used_count "
                "FROM promo_codes WHERE id = ?",
                (promo_id,),
            ) as cur:
                promo = await cur.fetchone()

            if promo is None:
                return False
            if not promo["is_active"]:
                return False
            max_uses = promo["max_uses"]
            used_count = promo["used_count"]
            if max_uses > 0 and used_count >= max_uses:
                return False

            await db.execute(
                "UPDATE promo_codes SET used_count = used_count + 1 WHERE id = ?",
                (promo_id,),
            )
            await db.commit()
            return True

    async def delete_promo(self, promo_id: str) -> bool:
        rc = await self._execute_ret_rowcount(
            "DELETE FROM promo_codes WHERE id = ?", (promo_id,)
        )
        return rc > 0

    async def toggle_promo(self, promo_id: str) -> bool:
        """Toggle the ``is_active`` flag.

        Returns the **new** state (*True* = active) or *False* if the
        promo code does not exist.
        """
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row

            async with db.execute(
                "SELECT is_active FROM promo_codes WHERE id = ?", (promo_id,)
            ) as cur:
                promo = await cur.fetchone()

            if promo is None:
                return False

            new_val = 0 if promo["is_active"] else 1
            await db.execute(
                "UPDATE promo_codes SET is_active = ? WHERE id = ?",
                (new_val, promo_id),
            )
            await db.commit()
            return bool(new_val)

    @staticmethod
    def _row_to_promo(row: aiosqlite.Row) -> PromoCode:
        data = dict(row)
        data["is_active"] = bool(data["is_active"])
        return PromoCode(**data)

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    async def get_stats(self) -> dict:
        """Return aggregate statistics as a dictionary."""
        await self._ensure_db()

        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row

            async with db.execute(
                "SELECT COUNT(*) AS total_orders, "
                "COALESCE(SUM(total), 0) AS total_revenue, "
                "COALESCE(AVG(total), 0) AS avg_order "
                "FROM orders"
            ) as cur:
                agg = await cur.fetchone()

            async with db.execute(
                "SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status"
            ) as cur:
                status_rows = await cur.fetchall()

        orders_by_status = {r["status"]: r["cnt"] for r in status_rows}
        top_products = await self.get_top_products(5)

        return {
            "total_orders": agg["total_orders"],
            "total_revenue": agg["total_revenue"],
            "avg_order": round(agg["avg_order"], 2),
            "orders_by_status": orders_by_status,
            "top_products": top_products,
        }

    async def get_top_products(self, limit: int = 5) -> List[dict]:
        """Return top-selling products aggregated from order history.

        Parses the JSON-serialised items stored in each non-cancelled
        order, groups by product, and returns a list sorted by total
        quantity sold (descending).

        Returns
        -------
        List[dict]
            Each dict contains ``product_id``, ``title``, ``count``
            (total units sold), and ``revenue`` (price × count).
        """
        rows = await self._fetchall(
            "SELECT items_json FROM orders WHERE status != 'cancelled'"
        )

        product_counts: dict[str, dict] = {}
        for row in rows:
            items = json.loads(row["items_json"])
            for item in items:
                pid = item["product_id"]
                qty = item.get("quantity", 1)
                if pid not in product_counts:
                    product_counts[pid] = {"count": 0, "revenue": 0.0}
                product_counts[pid]["count"] += qty

        result: List[dict] = []
        for pid, data in sorted(
            product_counts.items(), key=lambda x: x[1]["count"], reverse=True
        )[:limit]:
            product = await self.get_product(pid)
            title = product.title if product else "Unknown"
            price = product.price if product else 0
            result.append(
                {
                    "product_id": pid,
                    "title": title,
                    "count": data["count"],
                    "revenue": price * data["count"],
                }
            )

        return result
