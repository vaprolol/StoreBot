from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.keyboards.reply import main_menu_kb, remove_kb

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """Welcome message with main menu."""
    user = message.from_user
    assert user is not None

    await message.answer(
        f"👋 <b>Привет, {user.first_name}!</b>\n\n"
        "Добро пожаловать в наш магазин электроники 🏪\n\n"
        "🛍 <b>Каталог</b> — смотри товары по категориям\n"
        "🛒 <b>Корзина</b> — просмотр и оформление\n"
        "📞 <b>Поддержка</b> — связаться с нами\n\n"
        "Используй кнопки ниже для навигации 👇",
        reply_markup=main_menu_kb(),
    )


@router.message(F.text == "🛍 Каталог")
async def catalog_btn(message: Message) -> None:
    """Route to catalog handler via callback."""
    from app.handlers.catalog import show_categories
    await show_categories(message)


@router.message(F.text == "🛒 Корзина")
async def cart_btn(message: Message) -> None:
    """Route to cart handler via callback."""
    from app.handlers.cart import show_cart
    await show_cart(message)


@router.message(F.text == "📞 Поддержка")
async def support_btn(message: Message) -> None:
    """Show support contact info."""
    await message.answer(
        "📞 <b>Служба поддержки</b>\n\n"
        "По всем вопросам обращайтесь:\n"
        "✉️ @support_username\n"
        "📧 support@example.com\n\n"
        "Мы работаем ежедневно с 10:00 до 20:00",
        reply_markup=main_menu_kb(),
    )
