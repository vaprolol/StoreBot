from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup

from app.database.models import Category, Product
from app.utils.helpers import paginate, format_price


# ---------------------------------------------------------------------------
# CallbackData Factories — type-safe, no magic strings
# ---------------------------------------------------------------------------

class CatalogCB(CallbackData, prefix="cat"):
    """Catalog navigation.
    
    Note: str|None instead of str="" because aiogram 3.13.1 has a bug
    where unpack converts empty defaults to None instead of "".
    """
    action: str  # list_categories | list_products | show_product | page
    category_id: str | None = None
    product_id: str | None = None
    page: int = 0


class CartCB(CallbackData, prefix="cart"):
    """Cart operations."""
    action: str  # add | remove | clear | checkout | none
    product_id: str | None = None
    page: int = 0


class AdminCB(CallbackData, prefix="admin"):
    """Admin operations."""
    action: str
    product_id: str | None = None
    page: int = 0


class OrderCB(CallbackData, prefix="order"):
    """Order management."""
    action: str  # view | confirm | cancel
    order_id: str | None = None


class ReviewCB(CallbackData, prefix="rev"):
    """Review / rating."""
    action: str  # rate | text | skip
    product_id: str | None = None
    rating: int = 0


class PromoCB(CallbackData, prefix="promo"):
    """Promo code operations."""
    action: str  # apply | remove | create | delete | toggle
    promo_id: str | None = None
    code: str | None = None


# ---------------------------------------------------------------------------
# Builder helpers
# ---------------------------------------------------------------------------

def categories_kb(categories: list[Category]) -> InlineKeyboardMarkup:
    """Render category grid – 2 columns."""
    builder = InlineKeyboardBuilder()
    for cat in categories:
        builder.button(
            text=f"{cat.emoji} {cat.name}",
            callback_data=CatalogCB(
                action="list_products",
                category_id=cat.id,
            ),
        )
    builder.adjust(2)
    return builder.as_markup()


def products_kb(
    products: list[Product],
    category_id: str,
    page: int = 0,
) -> InlineKeyboardMarkup:
    """Render product list with pagination."""
    builder = InlineKeyboardBuilder()
    page_items, current_page, total_pages = paginate(products, page)

    for product in page_items:
        builder.button(
            text=f"{product.title} — {format_price(product.price)}",
            callback_data=CatalogCB(
                action="show_product",
                category_id=category_id,
                product_id=product.id,
            ),
        )

    builder.adjust(1)

    # Pagination row
    nav_builder = InlineKeyboardBuilder()
    if current_page > 0:
        nav_builder.button(
            text="⬅️ Назад",
            callback_data=CatalogCB(
                action="page", category_id=category_id, page=current_page - 1
            ),
        )
    nav_builder.button(
        text=f"📄 {current_page + 1}/{total_pages}",
        callback_data=CatalogCB(action="page", category_id=category_id, page=current_page),
    )
    if current_page < total_pages - 1:
        nav_builder.button(
            text="➡️ Вперед",
            callback_data=CatalogCB(
                action="page", category_id=category_id, page=current_page + 1
            ),
        )
    nav_builder.adjust(3)

    # Back to categories
    back_builder = InlineKeyboardBuilder()
    back_builder.button(
        text="◀️ Назад к категориям",
        callback_data=CatalogCB(action="list_categories"),
    )

    builder.attach(nav_builder)
    builder.attach(back_builder)

    return builder.as_markup()


def product_card_kb(
    product: Product,
    category_id: str,
    quantity: int = 0,
) -> InlineKeyboardMarkup:
    """Single product card with smart add-to-cart button.
    
    When product is already in cart, shows current quantity and
    an "add more" button — instant feedback without extra messages.
    """
    builder = InlineKeyboardBuilder()
    if quantity > 0:
        builder.button(
            text=f"✅ В корзине ({quantity})",
            callback_data=CartCB(action="none"),
        )
        builder.button(
            text="➕ Добавить ещё",
            callback_data=CartCB(action="add", product_id=product.id),
        )
        builder.adjust(2)
    else:
        builder.button(
            text="🛒 Добавить в корзину",
            callback_data=CartCB(action="add", product_id=product.id),
        )
        builder.adjust(1)

    builder.button(
        text="◀️ Назад",
        callback_data=CatalogCB(action="list_products", category_id=category_id),
    )
    return builder.as_markup()


def cart_kb(
    product_ids: list[str],
    page: int = 0,
    promo_code: str = "",
) -> InlineKeyboardMarkup:
    """Cart view with per-item remove, promo code, and actions."""
    builder = InlineKeyboardBuilder()
    page_items, current_page, total_pages = paginate(product_ids, page)

    for pid in page_items:
        builder.button(
            text=f"❌ {pid}",  # Will be formatted on render
            callback_data=CartCB(action="remove", product_id=pid),
        )

    builder.adjust(1)

    # Promo code row
    promo_builder = InlineKeyboardBuilder()
    if promo_code:
        promo_builder.button(
            text=f"✅ Промокод: {promo_code}",
            callback_data=CartCB(action="remove_promo"),
        )
    else:
        promo_builder.button(
            text="💳 Ввести промокод",
            callback_data=CartCB(action="promo"),
        )
    promo_builder.adjust(1)

    # Action buttons
    actions = InlineKeyboardBuilder()
    actions.button(
        text="📦 Оформить заказ",
        callback_data=CartCB(action="checkout"),
    )
    actions.button(
        text="🗑 Очистить корзину",
        callback_data=CartCB(action="clear"),
    )
    actions.button(
        text="◀️ В каталог",
        callback_data=CatalogCB(action="list_categories"),
    )
    actions.adjust(1)

    builder.attach(promo_builder)
    builder.attach(actions)
    return builder.as_markup()


def admin_products_kb(
    products: list[Product],
    action: str,
    page: int = 0,
) -> InlineKeyboardMarkup:
    """Product selection list for admin actions."""
    builder = InlineKeyboardBuilder()
    page_items, current_page, total_pages = paginate(products, page)

    for p in page_items:
        builder.button(
            text=f"{p.title} — {format_price(p.price)}",
            callback_data=AdminCB(action=action, product_id=p.id),
        )
    builder.adjust(1)

    nav = InlineKeyboardBuilder()
    if current_page > 0:
        nav.button(
            text="⬅️",
            callback_data=AdminCB(action=action, page=current_page - 1),
        )
    nav.button(text=f"{current_page + 1}/{total_pages}", callback_data=AdminCB(action="none"))
    if current_page < total_pages - 1:
        nav.button(
            text="➡️",
            callback_data=AdminCB(action=action, page=current_page + 1),
        )
    nav.button(
        text="◀️ Отмена",
        callback_data=AdminCB(action="cancel"),
    )
    nav.adjust(4)
    builder.attach(nav)
    return builder.as_markup()


def confirm_delete_kb(product_id: str) -> InlineKeyboardMarkup:
    """Confirm/cancel product deletion."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ Да, удалить",
        callback_data=AdminCB(action="confirm_delete", product_id=product_id),
    )
    builder.button(
        text="❌ Отмена",
        callback_data=AdminCB(action="cancel"),
    )
    builder.adjust(1)
    return builder.as_markup()


def orders_kb(orders: list) -> InlineKeyboardMarkup:
    """List of orders."""
    builder = InlineKeyboardBuilder()
    for order in orders[:10]:
        status_emoji = {"new": "🆕", "confirmed": "✅", "completed": "✔️", "cancelled": "❌"}
        emoji = status_emoji.get(order.status, "❓")
        builder.button(
            text=f"{emoji} Заказ #{order.id[:8]} — {order.total:,.0f}₽",
            callback_data=OrderCB(action="view", order_id=order.id),
        )
    builder.adjust(1)
    builder.button(
        text="◀️ Назад",
        callback_data=AdminCB(action="menu"),
    )
    return builder.as_markup()
