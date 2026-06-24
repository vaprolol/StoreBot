import uuid
from datetime import datetime

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.enums import ParseMode

from app.database.models import Order, CartItem
from app.keyboards.inline import OrderCB
from app.keyboards.reply import main_menu_kb, remove_kb, admin_menu_kb
from app.keyboards.inline import ReviewCB
from app.utils.helpers import format_price
from config import config

router = Router(name="order")


@router.message(F.contact)
async def contact_received(message: Message) -> None:
    """Process contact sharing — create order."""
    from bot import storage

    user_id = message.from_user.id
    contact = message.contact
    cart = await storage.get_cart(user_id)

    if not cart.items:
        await message.answer("❌ Ваша корзина пуста.", reply_markup=main_menu_kb())
        return

    # Calculate total
    total = 0.0
    items_text_lines = []
    for item in cart.items:
        product = await storage.get_product(item.product_id)
        if not product:
            continue
        subtotal = product.price * item.quantity
        total += subtotal
        items_text_lines.append(f"• {product.title} × {item.quantity} — {format_price(subtotal)}")

    # Save ordered product IDs before clearing cart
    ordered_product_ids = list(set(item.product_id for item in cart.items))

    # Create order
    order_id = str(uuid.uuid4())
    order = Order(
        id=order_id,
        user_id=user_id,
        contact_phone=contact.phone_number,
        contact_name=f"{contact.first_name} {contact.last_name or ''}".strip(),
        items=cart.items.copy(),
        total=total,
        status="new",
        created_at=datetime.now().isoformat(),
    )
    await storage.create_order(order)

    # Clear cart
    cart.items.clear()
    await storage.save_cart(cart)

    # Confirmation to user
    await message.answer(
        f"✅ <b>Заказ оформлен!</b>\n\n"
        f"📋 <b>Номер заказа:</b> #{order_id[:8].upper()}\n"
        f"{chr(10).join(items_text_lines)}\n\n"
        f"━━━━━━━━━━━━━━━\n"
        f"💵 <b>Итого:</b> {format_price(total)}\n\n"
        f"📱 <b>Контакт:</b> {order.contact_phone}\n"
        f"👤 <b>Имя:</b> {order.contact_name}\n\n"
        f"Скоро с вами свяжется наш менеджер ✅",
        reply_markup=main_menu_kb(),
    )

    # Ask for review on each product (after order confirmation)
    from app.handlers.reviews import ask_review
    reviewed = set()
    for pid in ordered_product_ids:
        product = await storage.get_product(pid)
        if product and product.id not in reviewed:
            reviewed.add(product.id)
            await ask_review(message, product.id, product.title)

    # Notify admins
    for admin_id in config.admin_ids:
        try:
            await message.bot.send_message(
                admin_id,
                f"🆕 <b>Новый заказ!</b>\n\n"
                f"📋 #{order_id[:8].upper()}\n"
                f"{chr(10).join(items_text_lines)}\n\n"
                f"💵 <b>Сумма:</b> {format_price(total)}\n"
                f"📱 {order.contact_phone}\n"
                f"👤 {order.contact_name}",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass  # Admin may have blocked the bot


@router.message(F.text == "◀️ Назад")
async def back_to_main(message: Message) -> None:
    """Back button during checkout."""
    await message.answer("Главное меню:", reply_markup=main_menu_kb())
