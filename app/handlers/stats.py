"""Admin statistics — order stats, revenue, top products."""

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup

from app.filters.admin import IsAdminFilter
from app.keyboards.inline import AdminCB
from app.utils.helpers import format_price

router = Router(name="stats")

# ---------------------------------------------------------------------------
# Status emoji lookup
# ---------------------------------------------------------------------------

STATUS_EMOJI: dict[str, str] = {
    "new": "🆕",
    "confirmed": "✅",
    "completed": "✔️",
    "cancelled": "❌",
}

# ---------------------------------------------------------------------------
# Pure helpers (testable without aiogram)
# ---------------------------------------------------------------------------


def _build_stats_text(stats: dict) -> str:
    """Format stats dict into a beautiful HTML message."""
    lines: list[str] = ["📊 <b>Статистика магазина</b>\n"]

    # ── Core numbers ──────────────────────────────────────────
    lines.append(f"📋 <b>Всего заказов:</b> {stats['total_orders']}")
    lines.append(f"💰 <b>Выручка:</b> {format_price(stats['total_revenue'])}")
    lines.append(f"📊 <b>Средний чек:</b> {format_price(stats['avg_order'])}")

    # ── Orders by status ──────────────────────────────────────
    status_parts: list[str] = []
    for status in ("new", "confirmed", "completed", "cancelled"):
        count = stats["orders_by_status"].get(status, 0)
        emoji = STATUS_EMOJI.get(status, "❓")
        status_parts.append(f"{emoji} {count}")
    lines.append(f"📈 <b>Статусы:</b> {' | '.join(status_parts)}")

    # ── Top products ──────────────────────────────────────────
    lines.append("")
    lines.append("🏆 <b>Топ товаров:</b>")
    top = stats.get("top_products", [])
    if top:
        for i, p in enumerate(top, start=1):
            lines.append(
                f"  {i}. {p['title']} — {p['count']} шт. "
                f"({format_price(p['revenue'])})"
            )
    else:
        lines.append("  Нет данных")

    return "\n".join(lines)


def stats_kb() -> InlineKeyboardMarkup:
    """Inline keyboard with a single refresh button."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🔄 Обновить",
        callback_data=AdminCB(action="stats"),
    )
    return builder.as_markup()


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------


@router.message(F.text == "📊 Статистика", IsAdminFilter())
async def cmd_stats(message: Message) -> None:
    """Show store statistics."""
    from bot import storage

    stats = await storage.get_stats()
    text = _build_stats_text(stats)

    await message.answer(text, reply_markup=stats_kb())


@router.callback_query(AdminCB.filter(F.action == "stats"), IsAdminFilter())
async def cq_stats_refresh(query: CallbackQuery) -> None:
    """Refresh statistics in-place."""
    from bot import storage

    stats = await storage.get_stats()
    text = _build_stats_text(stats)

    await query.message.edit_text(text, reply_markup=stats_kb())
    await query.answer("🔄 Статистика обновлена")
