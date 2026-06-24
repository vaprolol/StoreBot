from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from app.database.models import CartItem
from app.keyboards.inline import CartCB, cart_kb, CatalogCB, categories_kb
from app.keyboards.reply import main_menu_kb, contact_kb
from app.utils.helpers import format_price

router = Router(name="cart")


async def show_cart(target: Message | CallbackQuery, page: int = 0, promo_code: str = "", promo_discount: float = 0.0) -> None:
    """Display the user's cart with all items and optional promo discount."""
    from bot import storage

    user_id = target.from_user.id
    cart = await storage.get_cart(user_id)

    if not cart.items:
        text = "🛒 <b>Корзина пуста</b>\n\nДобавьте товары из каталога!"
        from app.keyboards.reply import main_menu_kb
        reply_kb = main_menu_kb()
    else:
        # Build cart summary
        lines = []
        total = 0.0
        product_ids = []
        for item in cart.items:
            product = await storage.get_product(item.product_id)
            if not product:
                continue
            product_ids.append(product.id)
            subtotal = product.price * item.quantity
            total += subtotal
            lines.append(
                f"• <b>{product.title}</b>\n"
                f"  {item.quantity} × {format_price(product.price)} = <b>{format_price(subtotal)}</b>"
            )

        text = (
            "🛒 <b>Ваша корзина</b>\n\n"
            + "\n\n".join(lines)
            + f"\n\n━━━━━━━━━━━━━━━\n"
            f"💵 <b>Сумма:</b> {format_price(total)}"
        )

        # Apply promo discount if present
        if promo_code and promo_discount > 0:
            final_total = max(0, total - promo_discount)
            text += f"\n💳 <b>Промокод:</b> {promo_code} <b>-{format_price(promo_discount)}</b>"
            text += f"\n💵 <b>Итого:</b> {format_price(final_total)}"
        else:
            text += f"\n💵 <b>Итого:</b> {format_price(total)}"
            final_total = total

        # Build cart keyboard with promo button
        from app.keyboards.inline import cart_kb
        from app.keyboards.inline import PromoCB
        reply_kb = cart_kb(product_ids, promo_code=promo_code if promo_code else "")

    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=reply_kb)
        await target.answer()
    else:
        await target.answer(text, reply_markup=reply_kb)


# ---------------------------------------------------------------------------
# Callback handlers
# ---------------------------------------------------------------------------


@router.callback_query(CartCB.filter(F.action == "none"))
async def cq_cart_none(query: CallbackQuery) -> None:
    """No-op for info-only buttons (e.g. '✅ В корзине (N)')."""
    await query.answer()


@router.callback_query(CartCB.filter(F.action == "add"))
async def cq_add_to_cart(query: CallbackQuery, callback_data: CartCB) -> None:
    """Add product to cart and INSTANTLY update the button state."""
    from bot import storage

    user_id = query.from_user.id
    cart = await storage.get_cart(user_id)
    product = await storage.get_product(callback_data.product_id)

    if not product:
        await query.answer("❌ Товар не найден!", show_alert=True)
        return

    # Check if product already in cart
    existing = next((i for i in cart.items if i.product_id == callback_data.product_id), None)
    if existing:
        existing.quantity += 1
    else:
        cart.items.append(CartItem(product_id=callback_data.product_id, quantity=1))

    await storage.save_cart(cart)

    # Refresh the inline keyboard on the SAME message — instant visual feedback
    new_qty = existing.quantity if existing else 1
    from app.keyboards.inline import product_card_kb
    new_kb = product_card_kb(product, product.category_id, new_qty)
    
    await query.message.edit_reply_markup(reply_markup=new_kb)
    await query.answer(f"✅ {product.title} — в корзине ({new_qty} шт.)", show_alert=False)


@router.callback_query(CartCB.filter(F.action == "remove"))
async def cq_remove_from_cart(query: CallbackQuery, callback_data: CartCB) -> None:
    """Remove product from cart."""
    from bot import storage

    user_id = query.from_user.id
    cart = await storage.get_cart(user_id)
    cart.items = [i for i in cart.items if i.product_id != callback_data.product_id]
    await storage.save_cart(cart)
    await show_cart(query)


@router.callback_query(CartCB.filter(F.action == "clear"))
async def cq_clear_cart(query: CallbackQuery, callback_data: CartCB) -> None:
    """Clear entire cart."""
    from bot import storage

    user_id = query.from_user.id
    cart = await storage.get_cart(user_id)
    cart.items.clear()
    await storage.save_cart(cart)
    await show_cart(query)


@router.callback_query(CartCB.filter(F.action == "promo"))
async def cq_cart_promo(query: CallbackQuery, callback_data: CartCB, state: FSMContext) -> None:
    """User wants to enter a promo code."""
    from app.handlers.promos import UserPromoStates
    await state.set_state(UserPromoStates.enter_code)
    await query.message.edit_text(
        "💳 Введите <b>промокод</b> одним сообщением:"
    )
    await query.answer()


@router.callback_query(CartCB.filter(F.action == "remove_promo"))
async def cq_cart_remove_promo(query: CallbackQuery, state: FSMContext) -> None:
    """Remove promo code from cart."""
    await state.update_data(promo_code=None, promo_discount=0.0)
    await show_cart(query)
    await query.answer("✅ Промокод убран")


@router.callback_query(CartCB.filter(F.action == "checkout"))
async def cq_checkout(query: CallbackQuery, callback_data: CartCB) -> None:
    """Start checkout — request contact."""
    from bot import storage

    user_id = query.from_user.id
    cart = await storage.get_cart(user_id)

    if not cart.items:
        await query.answer("🛒 Корзина пуста!", show_alert=True)
        return

    await query.message.delete()
    await query.message.answer(
        "📦 <b>Оформление заказа</b>\n\n"
        "Для оформления заказа нам нужен ваш номер телефона.\n"
        "Нажмите кнопку ниже, чтобы отправить контакт 👇",
        reply_markup=contact_kb(),
    )
    await query.answer()
