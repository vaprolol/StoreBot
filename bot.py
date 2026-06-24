"""
Telegram Store Bot — универсальный шаблон для Telegram-магазина.

aiogram 3.x, модульная архитектура.
Поддерживает JSON (портативный) и SQLite (продакшен) хранение.
Готов к продаже любому клиенту с минимальной адаптацией.
"""

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import ErrorEvent

from config import config
from app.database.base import StorageBase
from app.middlewares.throttle import ThrottlingMiddleware


# ---------------------------------------------------------------------------
# Storage factory — swap between JSON (zero-config) and SQLite (production)
# ---------------------------------------------------------------------------

def create_storage() -> StorageBase:
    """Create storage instance based on config."""
    if config.storage_type == "json":
        from app.database.json_storage import JsonStorage
        storage = JsonStorage()
        logging.info("📦 Using JSON storage (data/*.json)")
        return storage
    else:
        from app.database.sqlite_storage import AiosqliteStorage
        storage = AiosqliteStorage(db_path="data/store.db")
        logging.info("🗄️  Using SQLite storage (data/store.db)")
        return storage


# Global storage instance — imported by handlers via `from bot import storage`
storage: StorageBase = create_storage()


def create_dispatcher() -> Dispatcher:
    """Build the dispatcher with all routers and middlewares."""

    dp = Dispatcher()

    # ── Global error handler — prints ALL exceptions to terminal ─
    @dp.errors()
    async def global_error_handler(event: ErrorEvent):
        import traceback
        print(f"\n{'='*60}")
        print(f"❌ GLOBAL ERROR: {event.exception}")
        print(f"   Update: {event.update}")
        traceback.print_exception(type(event.exception), event.exception, event.exception.__traceback__)
        print(f"{'='*60}\n")

    # ── Middlewares ──────────────────────────────────────────────
    dp.message.middleware(ThrottlingMiddleware(rate_limit=config.throttle_rate))
    dp.callback_query.middleware(ThrottlingMiddleware(rate_limit=config.throttle_rate))

    # ── Routers ──────────────────────────────────────────────────
    from app.handlers.start import router as start_router
    from app.handlers.catalog import router as catalog_router
    from app.handlers.cart import router as cart_router
    from app.handlers.order import router as order_router
    from app.handlers.admin import router as admin_router
    from app.handlers.stats import router as stats_router
    from app.handlers.reviews import router as reviews_router
    from app.handlers.promos import router as promos_router

    dp.include_routers(
        start_router,
        catalog_router,
        cart_router,
        order_router,
        admin_router,
        stats_router,
        reviews_router,
        promos_router,
    )

    return dp


async def main() -> None:
    """Application entry point."""

    # Validate config
    if not config.bot_token:
        logging.error("❌ BOT_TOKEN not set! Copy .env.example → .env and fill it.")
        sys.exit(1)

    if not config.admin_ids:
        logging.warning("⚠️  ADMIN_IDS not set — admin panel won't be accessible.")

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher()

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(name)-12s | %(levelname)-7s | %(message)s",
        force=True,  # override any existing config
    )
    # Make all bot loggers visible
    logging.getLogger("catalog").setLevel(logging.INFO)
    asyncio.run(main())
