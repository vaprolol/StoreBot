import os
from dataclasses import dataclass, field
from typing import List

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    """Application configuration loaded from environment."""

    bot_token: str = os.getenv("BOT_TOKEN", "")

    # Comma-separated list of Telegram user IDs who are admins
    admin_ids: List[int] = field(
        default_factory=lambda: [
            int(x.strip())
            for x in os.getenv("ADMIN_IDS", "").split(",")
            if x.strip().isdigit()
        ]
    )

    # Paths
    products_file: str = "data/products.json"
    categories_file: str = "data/categories.json"
    orders_dir: str = "data/orders"

    # UI
    items_per_page: int = 6
    currency: str = "₽"

    # Storage: "json" or "sqlite"
    storage_type: str = os.getenv("STORAGE_TYPE", "sqlite")

    # Throttling
    throttle_rate: float = 0.5  # seconds between messages


config = Config()
