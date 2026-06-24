import logging

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InputMediaPhoto
from aiogram.fsm.context import FSMContext

from app.database.models import Product
from app.keyboards.inline import (
    CatalogCB,
    categories_kb,
    products_kb,
    product_card_kb,
)
from app.keyboards.reply import main_menu_kb
from app.utils.helpers import format_price

logger = logging.getLogger("catalog")

router = Router(name="catalog")


async def show_categories(message: Message | CallbackQuery) -> None:
    """Display all product categories."""
    from bot import storage

    categories = await storage.get_categories()

    text = "🛍 <b>Каталог товаров</b>\n\nВыберите категорию:"

    if isinstance(message, CallbackQuery):
        await message.message.edit_text(text, reply_markup=categories_kb(categories))
        await message.answer()
    else:
        await message.answer(text, reply_markup=categories_kb(categories))


async def show_products(
    target: Message | CallbackQuery,
    category_id: str,
    page: int = 0,
) -> None:
    """Display products in a category with pagination."""
    from bot import storage

    category = await storage.get_category(category_id)
    if not category:
        await show_categories(target)
        return

    products = await storage.get_products(category_id)

    text = (
        f"{category.emoji} <b>{category.name}</b>\n\n"
        f"Товаров в категории: {len(products)}\n"
        "Выберите товар:"
    )

    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=products_kb(products, category_id, page))
        await target.answer()
    else:
        await target.answer(text, reply_markup=products_kb(products, category_id, page))


async def show_product_card(target: Message | CallbackQuery, product_id: str, category_id: str) -> None:
    """Display a single product card with photo, description and price.
    
    If the product is already in the user's cart, the button shows quantity.
    """
    from bot import storage

    product = await storage.get_product(product_id)
    if not product:
        await show_products(target, category_id)
        return

    # Check cart state for smart button
    user_id = target.from_user.id
    cart = await storage.get_cart(user_id)
    cart_item = next((i for i in cart.items if i.product_id == product_id), None)
    quantity = cart_item.quantity if cart_item else 0

    # Show product rating if available
    from app.handlers.reviews import get_rating_display
    rating_text = await get_rating_display(product_id)
    rating_line = f"\n{rating_text}" if rating_text else ""

    text = (
        f"<b>{product.title}</b>\n\n"
        f"{product.description}\n\n"
        f"💰 <b>Цена:</b> {format_price(product.price)}"
        f"{rating_line}"
    )

    kb = product_card_kb(product, category_id, quantity)

    if isinstance(target, CallbackQuery):
        # Try to send with photo if available
        if product.photo_file_id:
            await target.message.delete()
            await target.message.answer_photo(
                photo=product.photo_file_id,
                caption=text,
                reply_markup=kb,
            )
        else:
            await target.message.edit_text(text, reply_markup=kb)
        await target.answer()
    else:
        if product.photo_file_id:
            await target.answer_photo(
                photo=product.photo_file_id,
                caption=text,
                reply_markup=kb,
            )
        else:
            await target.answer(text, reply_markup=kb)


# ---------------------------------------------------------------------------
# Callback Query handlers
# ---------------------------------------------------------------------------


@router.callback_query(CatalogCB.filter(F.action == "list_categories"))
async def cq_list_categories(query: CallbackQuery, callback_data: CatalogCB) -> None:
    logger.info(f"📋 User {query.from_user.id}: list_categories")
    await show_categories(query)


@router.callback_query(CatalogCB.filter(F.action == "list_products"))
async def cq_list_products(query: CallbackQuery, callback_data: CatalogCB) -> None:
    logger.info(f"📂 User {query.from_user.id}: list_products cat={callback_data.category_id}")
    await show_products(query, callback_data.category_id)


@router.callback_query(CatalogCB.filter(F.action == "show_product"))
async def cq_show_product(query: CallbackQuery, callback_data: CatalogCB) -> None:
    """Show product card with error handling."""
    logger.info(f"📦 User {query.from_user.id}: show_product id={callback_data.product_id}")
    try:
        await show_product_card(query, callback_data.product_id, callback_data.category_id)
        logger.info(f"✅ Product card shown for {callback_data.product_id}")
    except Exception as e:
        import traceback
        error_text = f"❌ Ошибка: {e}\n{traceback.format_exc()[:500]}"
        logger.error(error_text)
        print(error_text)
        try:
            await query.answer("❌ Произошла ошибка", show_alert=True)
        except Exception:
            pass


@router.callback_query(CatalogCB.filter(F.action == "page"))
async def cq_page(query: CallbackQuery, callback_data: CatalogCB) -> None:
    logger.info(f"📄 User {query.from_user.id}: page cat={callback_data.category_id} page={callback_data.page}")
    try:
        await show_products(query, callback_data.category_id, callback_data.page)
    except Exception as e:
        import traceback
        error_text = f"❌ Pagination error: {e}\n{traceback.format_exc()[:300]}"
        logger.error(error_text)
        print(error_text)
        await query.answer("❌ Ошибка", show_alert=True)
