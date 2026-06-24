from aiogram.filters import BaseFilter
from aiogram.types import Message

from config import config


class IsAdminFilter(BaseFilter):
    """Filter that checks if the user is in the admin list."""

    async def __call__(self, message: Message) -> bool:
        return message.from_user and message.from_user.id in config.admin_ids
