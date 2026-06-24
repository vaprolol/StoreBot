"""
Promo / discount code handler.

User flow:
  - "💳 Ввести промокод" button in cart → enter code → validate → apply discount
  - "❌ Убрать промокод" if promo already applied

Admin flow:
  - View all promos with status (active / inactive)
  - Create new promo (FSM: code → type → value → min_sum → max_uses → expires)
  - Delete promo
  - Toggle promo active/inactive
"""

from uuid import uuid4
from datetime import datetime

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.filters.admin import IsAdminFilter
from app.keyboards.inline import PromoCB, CartCB, AdminCB, CatalogCB
from app.database.models import PromoCode
from app.utils.helpers import format_price

router = Router(name="promos")

# ---------------------------------------------------------------------------
# In-memory store for applied promos:  user_id -> promo_code (uppercase string)
# Other modules can import get_applied_promo / clear_applied_promo.
# ---------------------------------------------------------------------------
_applied_promos: dict[int, str] = {}


def get_applied_promo_code(user_id: int) -> str | None:
    """Return the promo code currently applied to the user's cart, or None."""
    return _applied_promos.get(user_id)


def clear_applied_promo(user_id: int) -> None:
    """Remove the applied promo for a user (e.g. when cart is cleared)."""
    _applied_promos.pop(user_id, None)


# ---------------------------------------------------------------------------
# FSM States
# ---------------------------------------------------------------------------


class PromoStates(StatesGroup):
    """FSM states for promo code workflows."""

    # Admin: create promo
    create_code = State()
    create_type = State()
    create_value = State()
    create_min_sum = State()
    create_max_uses = State()
    create_expires = State()

    # User: enter code in cart
    user_enter_code = State()


# ---------------------------------------------------------------------------
# Inline keyboard helpers
# ---------------------------------------------------------------------------


def _cancel_kb() -> InlineKeyboardMarkup:
    """Simple inline keyboard with a single Cancel button."""
    builder = InlineKeyboardBuilder()
    builder.button(text="◀️ Отмена", callback_data=PromoCB(action="cancel"))
    return builder.as_markup()


def _promo_type_kb() -> InlineKeyboardMarkup:
    """Choose discount type: percent or fixed amount."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="📊 Процент (%)",
        callback_data=PromoCB(action="type_percent"),
    )
    builder.button(
        text="💰 Фиксированная сумма",
        callback_data=PromoCB(action="type_fixed"),
    )
    builder.adjust(1)
    builder.button(text="◀️ Отмена", callback_data=PromoCB(action="cancel"))
    return builder.as_markup()


def _promos_list_kb(promos: list[PromoCode]) -> InlineKeyboardMarkup:
    """Admin promo list with per-item actions."""
    builder = InlineKeyboardBuilder()
    for p in promos:
        status_icon = "🟢" if p.is_active else "🔴"
        uses_str = (
            f"{p.used_count}/{p.max_uses}" if p.max_uses > 0 else f"{p.used_count}/∞"
        )
        value_str = f"{p.value:.0f}%" if p.type == "percent" else f"{p.value:.0f}₽"
        builder.button(
            text=f"{status_icon} {p.code} — {value_str} ({uses_str})",
            callback_data=PromoCB(action="none"),
        )
        builder.button(
            text="🔁",
            callback_data=PromoCB(action="toggle", promo_id=p.id),
        )
        builder.button(
            text="❌",
            callback_data=PromoCB(action="delete", promo_id=p.id),
        )
        builder.adjust(3, repeat=True)

    builder.button(
        text="➕ Создать промокод",
        callback_data=PromoCB(action="create"),
    )
    builder.button(
        text="◀️ Назад",
        callback_data=AdminCB(action="menu"),
    )
    return builder.as_markup()


# ---------------------------------------------------------------------------
# Cart keyboard (with / without promo button)
# ---------------------------------------------------------------------------


def _cart_with_promo_kb(product_ids: list[str], has_promo: bool) -> InlineKeyboardMarkup:
    """Cart view keyboard — same layout as cart_kb + promo row."""
    builder = InlineKeyboardBuilder()

    # Per-item remove buttons (paginated – first page only for simplicity)
    for pid in product_ids[:6]:
        builder.button(
            text=f"❌ {pid}",
            callback_data=CartCB(action="remove", product_id=pid),
        )
    builder.adjust(1)

    # Action row
    actions = InlineKeyboardBuilder()
    actions.button(
        text="📦 Оформить заказ",
        callback_data=CartCB(action="checkout"),
    )
    actions.button(
        text="🗑 Очистить корзину",
        callback_data=CartCB(action="clear"),
    )
    actions.adjust(1)

    # Promo row
    promo_row = InlineKeyboardBuilder()
    if has_promo:
        promo_row.button(
            text="❌ Убрать промокод",
            callback_data=PromoCB(action="remove"),
        )
    else:
        promo_row.button(
            text="💳 Ввести промокод",
            callback_data=CartCB(action="promo"),
        )
    promo_row.adjust(1)

    # Back to catalog
    back = InlineKeyboardBuilder()
    back.button(
        text="◀️ В каталог",
        callback_data=CatalogCB(action="list_categories"),
    )

    builder.attach(actions)
    builder.attach(promo_row)
    builder.attach(back)
    return builder.as_markup()


# ---------------------------------------------------------------------------
# Build full cart text (including discount if promo applied)
# ---------------------------------------------------------------------------


async def _render_cart_with_promo(user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    """Build cart message text + keyboard, applying any active promo discount."""
    from bot import storage

    cart = await storage.get_cart(user_id)

    if not cart.items:
        text = "🛒 <b>Корзина пуста</b>\n\nДобавьте товары из каталога!"
        return text, None

    lines: list[str] = []
    total = 0.0
    product_ids: list[str] = []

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

    text_lines = [
        "🛒 <b>Ваша корзина</b>\n",
        "\n\n".join(lines),
        "\n━━━━━━━━━━━━━━━",
        f"💵 <b>Итого: {format_price(total)}</b>",
    ]

    has_promo = False
    promo_code_str = _applied_promos.get(user_id)

    if promo_code_str:
        promo = await storage.get_promo_by_code(promo_code_str)
        if promo and promo.is_active:
            has_promo = True
            # Calculate discount
            if promo.type == "percent":
                discount = total * promo.value / 100
            else:
                discount = promo.value

            # Discount cannot make total negative
            if discount > total:
                discount = total

            final_total = total - discount

            text_lines.append(f"🎟 Промокод: <b>{promo.code}</b>")
            text_lines.append(f"💳 Скидка: -{format_price(discount)}")
            text_lines.append("━━━━━━━━━━━━━━━")
            text_lines.append(f"💵 <b>К оплате: {format_price(final_total)}</b>")
        else:
            # Promo was applied but is no longer valid — remove silently
            _applied_promos.pop(user_id, None)

    text = "\n".join(text_lines)
    kb = _cart_with_promo_kb(product_ids, has_promo)
    return text, kb


# ===================================================================
# USER FLOW
# ===================================================================


@router.callback_query(CartCB.filter(F.action == "promo"))
async def cq_promo_enter_start(query: CallbackQuery, state: FSMContext) -> None:
    """User clicked '💳 Ввести промокод' — start code entry."""
    from bot import storage

    user_id = query.from_user.id
    cart = await storage.get_cart(user_id)

    if not cart.items:
        await query.answer("🛒 Корзина пуста!", show_alert=True)
        return

    if _applied_promos.get(user_id):
        await query.answer(
            "ℹ️ Промокод уже применён. Сначала уберите его.",
            show_alert=True,
        )
        return

    await state.set_state(PromoStates.user_enter_code)
    await query.message.edit_text(
        "🎟 <b>Введите промокод</b>\n\n"
        "Отправьте код одним сообщением или нажмите «Отмена»:",
        reply_markup=_cancel_kb(),
    )
    await query.answer()


@router.message(StateFilter(PromoStates.user_enter_code))
async def msg_promo_enter_code(message: Message, state: FSMContext) -> None:
    """User sent a promo code text — validate and apply."""
    from bot import storage

    if not message.text or not message.text.strip():
        return

    code = message.text.strip().upper()
    user_id = message.from_user.id

    promo = await storage.get_promo_by_code(code)

    # --- Validation ---
    if not promo:
        await message.answer(
            "❌ Промокод <b>не найден</b>. Проверьте правильность ввода "
            "или нажмите «Отмена»:",
            reply_markup=_cancel_kb(),
        )
        return

    if not promo.is_active:
        await message.answer(
            "❌ Этот промокод <b>неактивен</b>.",
            reply_markup=_cancel_kb(),
        )
        return

    # Check expiration
    if promo.expires_at:
        try:
            expires = datetime.fromisoformat(promo.expires_at)
            if datetime.now() > expires:
                await message.answer(
                    "❌ Срок действия промокода <b>истёк</b>.",
                    reply_markup=_cancel_kb(),
                )
                return
        except (ValueError, TypeError):
            pass  # Malformed date — skip check

    # Check max uses
    if promo.max_uses > 0 and promo.used_count >= promo.max_uses:
        await message.answer(
            "❌ Промокод <b>исчерпал</b> лимит использований.",
            reply_markup=_cancel_kb(),
        )
        return

    # Check min sum
    cart = await storage.get_cart(user_id)
    cart_total = 0.0
    for item in cart.items:
        product = await storage.get_product(item.product_id)
        if product:
            cart_total += product.price * item.quantity

    if promo.min_sum > 0 and cart_total < promo.min_sum:
        await message.answer(
            f"❌ <b>Минимальная сумма заказа:</b> {format_price(promo.min_sum)}\n"
            f"Ваша корзина: {format_price(cart_total)}\n\n"
            f"Добавьте товаров ещё на {format_price(promo.min_sum - cart_total)}.",
            reply_markup=_cancel_kb(),
        )
        return

    # --- Apply ---
    _applied_promos[user_id] = promo.code

    await state.clear()

    # Re-render cart with discount
    text, kb = await _render_cart_with_promo(user_id)
    if kb is None:
        from app.keyboards.reply import main_menu_kb
        await message.answer(text, reply_markup=main_menu_kb())
    else:
        msg = await message.answer(text, reply_markup=kb)
        # Delete the user's code message to keep chat clean
        try:
            await message.delete()
        except Exception:
            pass


@router.callback_query(PromoCB.filter(F.action == "remove"))
async def cq_promo_remove(query: CallbackQuery) -> None:
    """User clicked '❌ Убрать промокод'."""
    user_id = query.from_user.id
    _applied_promos.pop(user_id, None)

    text, kb = await _render_cart_with_promo(user_id)
    if kb is None:
        from app.keyboards.reply import main_menu_kb
        await query.message.edit_text(text, reply_markup=main_menu_kb())
    else:
        await query.message.edit_text(text, reply_markup=kb)
    await query.answer("✅ Промокод убран!")


# ===================================================================
# ADMIN FLOW
# ===================================================================


# --- Entry point ---


@router.message(F.text == "💳 Промокоды", IsAdminFilter())
async def admin_promo_list(message: Message) -> None:
    """Admin opened promo management (from admin keyboard)."""
    from bot import storage

    promos = await storage.get_all_promos()

    if not promos:
        await message.answer(
            "🎟 <b>Промокоды</b>\n\nПока нет ни одного промокода.",
            reply_markup=_promos_list_kb([]),
        )
        return

    await message.answer(
        "🎟 <b>Управление промокодами</b>\n\n"
        f"Всего промокодов: <b>{len(promos)}</b>",
        reply_markup=_promos_list_kb(promos),
    )


# --- Create promo (FSM) ---


@router.callback_query(PromoCB.filter(F.action == "create"), IsAdminFilter())
async def admin_promo_create_start(query: CallbackQuery, state: FSMContext) -> None:
    """Admin clicked '➕ Создать промокод' — start FSM."""
    await state.set_state(PromoStates.create_code)
    await query.message.edit_text(
        "✏️ Введите <b>код промокода</b>\n"
        "(например: <code>SAVE20</code>, <code>WELCOME</code>):",
        reply_markup=_cancel_kb(),
    )
    await query.answer()


@router.message(StateFilter(PromoStates.create_code), IsAdminFilter())
async def admin_promo_create_code(message: Message, state: FSMContext) -> None:
    """Admin entered promo code."""
    if not message.text or not message.text.strip():
        return
    code = message.text.strip().upper()
    if len(code) < 2 or len(code) > 30:
        await message.answer(
            "❌ Код должен быть от 2 до 30 символов. Попробуйте ещё раз:",
            reply_markup=_cancel_kb(),
        )
        return
    if not code.isalnum():
        await message.answer(
            "❌ Код должен содержать только буквы и цифры. Попробуйте ещё раз:",
            reply_markup=_cancel_kb(),
        )
        return

    await state.update_data(code=code)
    await state.set_state(PromoStates.create_type)
    await message.answer(
        f"🎟 Код: <b>{code}</b>\n\n"
        f"Выберите <b>тип скидки</b>:",
        reply_markup=_promo_type_kb(),
    )


@router.callback_query(PromoCB.filter(F.action == "type_percent"), IsAdminFilter())
async def admin_promo_create_type_percent(
    query: CallbackQuery, state: FSMContext
) -> None:
    await state.update_data(type="percent")
    await state.set_state(PromoStates.create_value)
    await query.message.edit_text(
        "📊 Введите <b>процент скидки</b> (число от 1 до 100):",
        reply_markup=_cancel_kb(),
    )
    await query.answer()


@router.callback_query(PromoCB.filter(F.action == "type_fixed"), IsAdminFilter())
async def admin_promo_create_type_fixed(
    query: CallbackQuery, state: FSMContext
) -> None:
    await state.update_data(type="fixed")
    await state.set_state(PromoStates.create_value)
    await query.message.edit_text(
        "💰 Введите <b>сумму скидки</b> (только число, например: 500):",
        reply_markup=_cancel_kb(),
    )
    await query.answer()


@router.message(StateFilter(PromoStates.create_value), IsAdminFilter())
async def admin_promo_create_value(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        return
    if not message.text.strip().isdigit():
        await message.answer("❌ Введите число. Попробуйте ещё раз:", reply_markup=_cancel_kb())
        return
    value = int(message.text.strip())
    if value <= 0:
        await message.answer("❌ Значение должно быть больше 0:", reply_markup=_cancel_kb())
        return

    data = await state.get_data()
    if data.get("type") == "percent" and value > 100:
        await message.answer("❌ Процент скидки не может быть больше 100:", reply_markup=_cancel_kb())
        return

    await state.update_data(value=value)
    await state.set_state(PromoStates.create_min_sum)
    await message.answer(
        "🛒 Введите <b>минимальную сумму заказа</b>\n"
        "(только число, или <code>0</code> чтобы пропустить):",
        reply_markup=_cancel_kb(),
    )


@router.message(StateFilter(PromoStates.create_min_sum), IsAdminFilter())
async def admin_promo_create_min_sum(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        return
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer("❌ Введите число или 0:", reply_markup=_cancel_kb())
        return

    await state.update_data(min_sum=float(raw))
    await state.set_state(PromoStates.create_max_uses)
    await message.answer(
        "🔢 Введите <b>максимальное количество использований</b>\n"
        "(или <code>0</code> для безлимита):",
        reply_markup=_cancel_kb(),
    )


@router.message(StateFilter(PromoStates.create_max_uses), IsAdminFilter())
async def admin_promo_create_max_uses(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        return
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer("❌ Введите число или 0:", reply_markup=_cancel_kb())
        return

    await state.update_data(max_uses=int(raw))
    await state.set_state(PromoStates.create_expires)
    await message.answer(
        "📅 Введите <b>дату окончания</b> в формате ГГГГ-ММ-ДД\n"
        "(или напишите <code>пропустить</code>):",
        reply_markup=_cancel_kb(),
    )


@router.message(StateFilter(PromoStates.create_expires), IsAdminFilter())
async def admin_promo_create_expires(message: Message, state: FSMContext) -> None:
    from bot import storage

    if not message.text or not message.text.strip():
        return

    raw = message.text.strip()
    expires_at: str | None = None

    if raw.lower() != "пропустить":
        # Validate date format
        try:
            datetime.strptime(raw, "%Y-%m-%d")
            expires_at = raw
        except ValueError:
            await message.answer(
                "❌ Неверный формат. Используйте <b>ГГГГ-ММ-ДД</b> "
                "(например: 2026-12-31) или напишите <code>пропустить</code>:",
                reply_markup=_cancel_kb(),
            )
            return

    data = await state.get_data()
    promo = PromoCode(
        id=f"promo_{uuid4().hex[:8]}",
        code=data["code"],
        type=data["type"],
        value=float(data["value"]),
        min_sum=data.get("min_sum", 0.0),
        max_uses=data.get("max_uses", 0),
        expires_at=expires_at,
        is_active=True,
    )

    await storage.create_promo(promo)
    await state.clear()

    # Show updated promo list
    promos = await storage.get_all_promos()
    value_str = (
        f"📊 {promo.value:.0f}%"
        if promo.type == "percent"
        else f"💰 {format_price(promo.value)}"
    )
    await message.answer(
        f"✅ <b>Промокод создан!</b>\n\n"
        f"🎟 <b>{promo.code}</b>\n"
        f"{value_str}",
        reply_markup=_promos_list_kb(promos),
    )


# --- Delete promo ---


@router.callback_query(PromoCB.filter(F.action == "delete"), IsAdminFilter())
async def admin_promo_delete(query: CallbackQuery, callback_data: PromoCB) -> None:
    """Admin clicked ❌ on a promo — delete it."""
    from bot import storage

    success = await storage.delete_promo(callback_data.promo_id)
    if not success:
        await query.answer("❌ Ошибка при удалении.", show_alert=True)
        return

    # Also clean up any active carts that had this promo
    promo = await storage.get_promo_by_code("")  # can't look up by id; skip cleanup
    _cleanup_deleted_promo(callback_data.promo_id)

    promos = await storage.get_all_promos()
    await query.message.edit_text(
        "🎟 <b>Управление промокодами</b>\n\n"
        f"Всего промокодов: <b>{len(promos)}</b>",
        reply_markup=_promos_list_kb(promos),
    )
    await query.answer("✅ Промокод удалён!")


def _cleanup_deleted_promo(promo_id: str) -> None:
    """Remove a deleted promo from all users' carts."""
    # We store code, not ID; iterate to find matching
    # Actually, we can't map ID→code easily, so we rely on validation at render time
    pass


# --- Toggle promo ---


@router.callback_query(PromoCB.filter(F.action == "toggle"), IsAdminFilter())
async def admin_promo_toggle(query: CallbackQuery, callback_data: PromoCB) -> None:
    """Admin clicked 🔁 on a promo — toggle active/inactive."""
    from bot import storage

    success = await storage.toggle_promo(callback_data.promo_id)
    if not success:
        await query.answer("❌ Ошибка переключения.", show_alert=True)
        return

    promos = await storage.get_all_promos()
    await query.message.edit_text(
        "🎟 <b>Управление промокодами</b>\n\n"
        f"Всего промокодов: <b>{len(promos)}</b>",
        reply_markup=_promos_list_kb(promos),
    )
    await query.answer("🔄 Статус изменён!")


# ===================================================================
# Cancel fallback
# ===================================================================


@router.callback_query(PromoCB.filter(F.action == "cancel"))
async def cq_promo_cancel(query: CallbackQuery, state: FSMContext) -> None:
    """Cancel any promo-related FSM and return to cart or menu."""
    await state.clear()

    user_id = query.from_user.id

    # If user came from cart, return to cart view
    text, kb = await _render_cart_with_promo(user_id)
    if kb is not None:
        await query.message.edit_text(text, reply_markup=kb)
        await query.answer("❌ Отменено.")
        return

    # Otherwise, go to main menu
    from app.keyboards.reply import main_menu_kb
    await query.message.edit_text("❌ Действие отменено.")
    await query.answer()


@router.callback_query(PromoCB.filter(F.action == "none"))
async def cq_promo_none(query: CallbackQuery) -> None:
    """No-op for info-only buttons."""
    await query.answer()
