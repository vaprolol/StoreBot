from uuid import uuid4

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext

from app.filters.admin import IsAdminFilter
from app.keyboards.inline import (
    AdminCB,
    admin_products_kb,
    confirm_delete_kb,
    orders_kb,
)
from app.keyboards.reply import admin_menu_kb, main_menu_kb, remove_kb
from app.states.admin_states import AdminStates
from app.database.models import Product
from app.utils.helpers import format_price

router = Router(name="admin")


# ---------------------------------------------------------------------------
# Admin entry
# ---------------------------------------------------------------------------


@router.message(Command("admin"), IsAdminFilter())
async def cmd_admin(message: Message) -> None:
    """Open admin panel."""
    await message.answer(
        "🔐 <b>Панель администратора</b>\n\n"
        "Выберите действие:",
        reply_markup=admin_menu_kb(),
    )


@router.message(F.text == "◀️ Выйти", IsAdminFilter())
async def admin_exit(message: Message) -> None:
    """Exit admin panel."""
    await message.answer("Главное меню:", reply_markup=main_menu_kb())


# ---------------------------------------------------------------------------
# Add product flow (FSM)
# ---------------------------------------------------------------------------


@router.message(F.text == "➕ Добавить товар", IsAdminFilter())
async def admin_add_product_start(message: Message, state: FSMContext) -> None:
    """Start add product flow — choose category."""
    from bot import storage
    categories = await storage.get_categories()

    if not categories:
        await message.answer("❌ Сначала добавьте категории в data/categories.json")
        return

    # Build inline keyboard with categories
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from app.keyboards.inline import AdminCB

    builder = InlineKeyboardBuilder()
    for cat in categories:
        builder.button(
            text=f"{cat.emoji} {cat.name}",
            callback_data=AdminCB(action="add_product_cat", product_id=cat.id),
        )
    builder.adjust(2)
    builder.button(text="◀️ Отмена", callback_data=AdminCB(action="cancel"))

    await message.answer("📁 Выберите категорию для товара:", reply_markup=builder.as_markup())
    await state.set_state(AdminStates.add_product_category)


@router.callback_query(AdminCB.filter(F.action == "add_product_cat"), IsAdminFilter())
async def admin_add_product_cat(query: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.update_data(category_id=callback_data.product_id)
    await state.set_state(AdminStates.add_product_title)
    await query.message.edit_text("✏️ Введите <b>название товара</b>:")
    await query.answer()


@router.message(StateFilter(AdminStates.add_product_title), IsAdminFilter())
async def admin_add_product_title(message: Message, state: FSMContext) -> None:
    if not message.text or len(message.text) > 100:
        await message.answer("❌ Название должно быть до 100 символов. Попробуйте ещё раз:")
        return
    await state.update_data(title=message.text.strip())
    await state.set_state(AdminStates.add_product_description)
    await message.answer("📝 Введите <b>описание товара</b>:")


@router.message(StateFilter(AdminStates.add_product_description), IsAdminFilter())
async def admin_add_product_desc(message: Message, state: FSMContext) -> None:
    if not message.text or len(message.text) > 1000:
        await message.answer("❌ Описание должно быть до 1000 символов. Попробуйте ещё раз:")
        return
    await state.update_data(description=message.text.strip())
    await state.set_state(AdminStates.add_product_price)
    await message.answer("💰 Введите <b>цену товара</b> (только число, например: 99990):")


@router.message(StateFilter(AdminStates.add_product_price), IsAdminFilter())
async def admin_add_product_price(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip().isdigit():
        await message.answer("❌ Введите цену числом (например: 99990):")
        return
    price = int(message.text.strip())
    if price <= 0:
        await message.answer("❌ Цена должна быть больше 0:")
        return
    await state.update_data(price=price)
    await state.set_state(AdminStates.add_product_photo)
    await message.answer(
        "🖼 Отправьте <b>фото товара</b> или напишите <code>пропустить</code>:",
        reply_markup=remove_kb(),
    )


@router.message(StateFilter(AdminStates.add_product_photo), F.photo, IsAdminFilter())
async def admin_add_product_photo(message: Message, state: FSMContext) -> None:
    """Save product with photo."""
    from bot import storage

    data = await state.get_data()
    photo = message.photo[-1]  # best quality

    product = Product(
        id=f"prod_{uuid4().hex[:8]}",
        category_id=data["category_id"],
        title=data["title"],
        description=data["description"],
        price=float(data["price"]),
        photo_file_id=photo.file_id,
    )

    await storage.add_product(product)
    await state.clear()

    await message.answer(
        f"✅ <b>Товар добавлен!</b>\n\n"
        f"📱 {product.title}\n"
        f"💰 {format_price(product.price)}",
        reply_markup=admin_menu_kb(),
    )


@router.message(StateFilter(AdminStates.add_product_photo), F.text.casefold() == "пропустить", IsAdminFilter())
async def admin_add_product_no_photo(message: Message, state: FSMContext) -> None:
    """Save product without photo."""
    from bot import storage

    data = await state.get_data()
    product = Product(
        id=f"prod_{uuid4().hex[:8]}",
        category_id=data["category_id"],
        title=data["title"],
        description=data["description"],
        price=float(data["price"]),
    )

    await storage.add_product(product)
    await state.clear()

    await message.answer(
        f"✅ <b>Товар добавлен без фото!</b>\n\n"
        f"📱 {product.title}\n"
        f"💰 {format_price(product.price)}",
        reply_markup=admin_menu_kb(),
    )


# ---------------------------------------------------------------------------
# Delete product flow
# ---------------------------------------------------------------------------


@router.message(F.text == "❌ Удалить товар", IsAdminFilter())
async def admin_delete_product_start(message: Message, state: FSMContext) -> None:
    from bot import storage
    categories = await storage.get_categories()
    products = []
    for cat in categories:
        products.extend(await storage.get_products(cat.id))

    if not products:
        await message.answer("❌ Нет товаров для удаления.", reply_markup=admin_menu_kb())
        return

    await message.answer(
        "🗑 <b>Выберите товар для удаления:</b>",
        reply_markup=admin_products_kb(products, "delete"),
    )
    await state.set_state(AdminStates.delete_product_select)


@router.callback_query(AdminCB.filter(F.action == "delete"), IsAdminFilter())
async def admin_delete_select(query: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.update_data(delete_product_id=callback_data.product_id)
    await state.set_state(AdminStates.delete_product_confirm)

    from bot import storage
    product = await storage.get_product(callback_data.product_id)
    if product:
        await query.message.edit_text(
            f"❓ Удалить <b>«{product.title}»</b>?\n\n"
            f"💰 {format_price(product.price)}",
            reply_markup=confirm_delete_kb(callback_data.product_id),
        )


@router.callback_query(AdminCB.filter(F.action == "confirm_delete"), IsAdminFilter())
async def admin_delete_confirm(query: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    from bot import storage
    success = await storage.delete_product(callback_data.product_id)
    await state.clear()

    if success:
        await query.message.edit_text("✅ Товар удалён!")
    else:
        await query.message.edit_text("❌ Ошибка при удалении товара.")
    await query.answer()


# ---------------------------------------------------------------------------
# Change price flow
# ---------------------------------------------------------------------------


@router.message(F.text == "💰 Изменить цену", IsAdminFilter())
async def admin_change_price_start(message: Message, state: FSMContext) -> None:
    from bot import storage
    categories = await storage.get_categories()
    products = []
    for cat in categories:
        products.extend(await storage.get_products(cat.id))

    if not products:
        await message.answer("❌ Нет товаров.", reply_markup=admin_menu_kb())
        return

    await message.answer(
        "💰 <b>Выберите товар для изменения цены:</b>",
        reply_markup=admin_products_kb(products, "change_price"),
    )
    await state.set_state(AdminStates.change_price_select)


@router.callback_query(AdminCB.filter(F.action == "change_price"), IsAdminFilter())
async def admin_change_price_select(query: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.update_data(price_product_id=callback_data.product_id)
    await state.set_state(AdminStates.change_price_new_value)

    from bot import storage
    product = await storage.get_product(callback_data.product_id)
    if product:
        await query.message.edit_text(
            f"💰 Текущая цена <b>«{product.title}»</b>: {format_price(product.price)}\n\n"
            f"Введите <b>новую цену</b> (только число):",
        )
        await query.answer()


@router.message(StateFilter(AdminStates.change_price_new_value), IsAdminFilter())
async def admin_change_price_value(message: Message, state: FSMContext) -> None:
    from bot import storage

    if not message.text or not message.text.strip().isdigit():
        await message.answer("❌ Введите цену числом (например: 99990):")
        return

    new_price = float(message.text.strip())
    if new_price <= 0:
        await message.answer("❌ Цена должна быть больше 0:")
        return

    data = await state.get_data()
    product_id = data.get("price_product_id")
    success = await storage.update_product_price(product_id, new_price)

    await state.clear()
    if success:
        await message.answer("✅ Цена обновлена!", reply_markup=admin_menu_kb())
    else:
        await message.answer("❌ Ошибка обновления цены.", reply_markup=admin_menu_kb())


# ---------------------------------------------------------------------------
# View orders
# ---------------------------------------------------------------------------


@router.message(F.text == "📋 Заказы", IsAdminFilter())
async def admin_orders(message: Message) -> None:
    from bot import storage
    orders = await storage.get_orders(limit=20)

    if not orders:
        await message.answer("📋 Нет заказов.", reply_markup=admin_menu_kb())
        return

    await message.answer(
        "📋 <b>Все заказы:</b>",
        reply_markup=orders_kb(orders),
    )


# ---------------------------------------------------------------------------
# New admin features: Stats, Promos, Reviews (routed to their handlers)
# ---------------------------------------------------------------------------


@router.message(F.text == "📊 Статистика", IsAdminFilter())
async def admin_stats_route(message: Message) -> None:
    """Forward to stats handler."""
    from app.handlers.stats import admin_stats
    await admin_stats(message)


@router.message(F.text == "💳 Промокоды", IsAdminFilter())
async def admin_promos_route(message: Message) -> None:
    """Forward to promo codes handler."""
    from app.handlers.promos import admin_promo_list
    await admin_promo_list(message)


@router.message(F.text == "📝 Отзывы", IsAdminFilter())
async def admin_reviews_route(message: Message) -> None:
    """Forward to reviews handler."""
    from app.handlers.reviews import admin_reviews_list
    await admin_reviews_list(message)


# ---------------------------------------------------------------------------
# Admin CB fallbacks
# ---------------------------------------------------------------------------


@router.callback_query(AdminCB.filter(F.action == "cancel"), IsAdminFilter())
async def admin_cancel(query: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await query.message.edit_text("❌ Действие отменено.")
    await query.answer()


@router.callback_query(AdminCB.filter(F.action == "menu"), IsAdminFilter())
async def admin_menu(query: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await query.message.delete()
    await query.message.answer(
        "🔐 <b>Панель администратора</b>",
        reply_markup=admin_menu_kb(),
    )
    await query.answer()


@router.callback_query(AdminCB.filter(F.action == "none"), IsAdminFilter())
async def admin_none(query: CallbackQuery) -> None:
    await query.answer()
