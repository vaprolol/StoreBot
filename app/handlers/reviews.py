"""Product reviews — rating 1-5, optional text, shown on product cards.

No chat spam — everything via inline keyboards and callbacks.
"""

import uuid
from datetime import datetime

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from app.database.models import Review
from app.keyboards.inline import ReviewCB, AdminCB
from app.utils.helpers import format_price

router = Router(name="reviews")


class ReviewStates(StatesGroup):
    """FSM for optional review text."""
    waiting_text = State()


# ---------------------------------------------------------------------------
# Public API — called from order handler after successful purchase
# ---------------------------------------------------------------------------

def review_kb(product_id: str):
    """Build 1-5 star rating inline keyboard."""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    for stars in range(1, 6):
        builder.button(
            text="⭐" * stars,
            callback_data=ReviewCB(
                action="rate", product_id=product_id, rating=stars
            ),
        )
    builder.adjust(5)
    builder.button(
        text="⏭ Пропустить",
        callback_data=ReviewCB(action="skip", product_id=product_id),
    )
    return builder.as_markup()


def review_text_kb(product_id: str):
    """Ask if user wants to leave text review."""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✏️ Написать отзыв",
        callback_data=ReviewCB(action="text", product_id=product_id),
    )
    builder.button(
        text="⏭ Пропустить",
        callback_data=ReviewCB(action="skip", product_id=product_id),
    )
    builder.adjust(1)
    return builder.as_markup()


async def ask_review(target: Message, product_id: str, product_title: str) -> None:
    """Send review request after successful order."""
    await target.answer(
        f"⭐️ <b>Оцените товар</b>\n\n"
        f"Как вам <b>{product_title}</b>?\n"
        f"Оцените от 1 до 5 звёзд:",
        reply_markup=review_kb(product_id),
    )


# ---------------------------------------------------------------------------
# Show rating on product card (imported by catalog handler)
# ---------------------------------------------------------------------------

async def get_rating_display(product_id: str) -> str:
    """Return formatted rating string for product card."""
    from bot import storage
    avg, count = await storage.get_product_rating(product_id)
    if count == 0:
        return ""
    stars = "⭐" * round(avg)
    return f"\n{stars} <b>{avg}</b> ({count} {'отзыв' if count == 1 else 'отзыва' if count < 5 else 'отзывов'})"


# ---------------------------------------------------------------------------
# Callback handlers
# ---------------------------------------------------------------------------


@router.callback_query(ReviewCB.filter(F.action == "rate"))
async def cq_rate_product(query: CallbackQuery, callback_data: ReviewCB) -> None:
    """Save rating and ask for optional text review."""
    from bot import storage

    review = Review(
        id=str(uuid.uuid4()),
        product_id=callback_data.product_id,
        user_id=query.from_user.id,
        rating=callback_data.rating,
        created_at=datetime.now().isoformat(),
    )
    await storage.add_review(review)

    await query.message.edit_text(
        f"✅ Спасибо за оценку!\n\n"
        f"Хотите оставить текстовый отзыв?",
        reply_markup=review_text_kb(callback_data.product_id),
    )
    await query.answer(f"⭐️ Оценка: {callback_data.rating}/5")


@router.callback_query(ReviewCB.filter(F.action == "text"))
async def cq_review_text(query: CallbackQuery, callback_data: ReviewCB, state: FSMContext) -> None:
    """Ask user to type their review text."""
    await state.update_data(product_id=callback_data.product_id)
    await state.set_state(ReviewStates.waiting_text)
    await query.message.edit_text(
        "✏️ Напишите ваш отзыв одним сообщением:"
    )
    await query.answer()


@router.callback_query(ReviewCB.filter(F.action == "skip"))
async def cq_review_skip(query: CallbackQuery) -> None:
    """Skip review — thank and dismiss."""
    await query.message.edit_text("✅ Спасибо! Ваше мнение важно для нас.")
    await query.answer()


@router.message(ReviewStates.waiting_text)
async def process_review_text(message: Message, state: FSMContext) -> None:
    """Save text review."""
    from bot import storage

    data = await state.get_data()
    if not message.text:
        await message.answer("❌ Пожалуйста, напишите текст отзыва:")
        return

    # Get existing review by user+product and update text
    product_id = data.get("product_id")
    review = Review(
        id=str(uuid.uuid4()),
        product_id=product_id,
        user_id=message.from_user.id,
        rating=5,
        text=message.text.strip(),
        created_at=datetime.now().isoformat(),
    )
    await storage.add_review(review)
    await state.clear()
    await message.answer("✅ Спасибо! Ваш отзыв сохранён.")


# ---------------------------------------------------------------------------
# Admin: view all reviews
# ---------------------------------------------------------------------------


async def admin_reviews_list(message: Message) -> None:
    """Show recent reviews for admin."""
    from bot import storage

    reviews = await storage.get_all_reviews(limit=15)
    if not reviews:
        await message.answer("📝 Нет отзывов.")
        return

    lines = ["📝 <b>Последние отзывы:</b>\n"]
    for r in reviews:
        product = await storage.get_product(r.product_id)
        title = product.title if product else "?"
        stars = "⭐" * r.rating
        lines.append(
            f"{stars} <b>{title}</b>\n"
            f"👤 ID: {r.user_id} | {r.text or '—'}"
        )

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Обновить", callback_data=AdminCB(action="reviews"))

    await message.answer("\n\n".join(lines), reply_markup=builder.as_markup())


@router.callback_query(AdminCB.filter(F.action == "reviews"))
async def cq_admin_reviews(query: CallbackQuery) -> None:
    """Refresh reviews inline."""
    from bot import storage

    reviews = await storage.get_all_reviews(limit=15)
    if not reviews:
        await query.message.edit_text("📝 Нет отзывов.")
        await query.answer()
        return

    lines = ["📝 <b>Последние отзывы:</b>\n"]
    for r in reviews:
        product = await storage.get_product(r.product_id)
        title = product.title if product else "?"
        stars = "⭐" * r.rating
        lines.append(
            f"{stars} <b>{title}</b>\n"
            f"👤 ID: {r.user_id} | {r.text or '—'}"
        )

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Обновить", callback_data=AdminCB(action="reviews"))

    await query.message.edit_text("\n\n".join(lines), reply_markup=builder.as_markup())
    await query.answer()
