import math
from typing import Tuple, List, Any

from config import config


def paginate(items: List[Any], page: int = 0) -> Tuple[List[Any], int, int]:
    """Split a list into pages. Returns (page_items, current_page, total_pages)."""
    per_page = config.items_per_page
    total_pages = max(1, math.ceil(len(items) / per_page))
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    end = start + per_page
    return items[start:end], page, total_pages


def format_price(price: float) -> str:
    """Format price with currency symbol and grouped thousands."""
    return f"{price:,.0f}{config.currency}".replace(",", " ")


def format_order_summary(items: List[Any], products_map: dict) -> Tuple[str, float]:
    """Build order summary text and total from cart items."""
    lines = []
    total = 0.0
    for item in items:
        product = products_map.get(item.product_id)
        if not product:
            continue
        subtotal = product.price * item.quantity
        total += subtotal
        lines.append(
            f"• {product.title} × {item.quantity} — {format_price(subtotal)}"
        )
    text = "\n".join(lines) if lines else "Корзина пуста"
    return text, total
