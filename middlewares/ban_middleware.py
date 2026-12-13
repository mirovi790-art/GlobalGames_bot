from typing import Callable, Dict, Any, Awaitable
from datetime import datetime
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject
from database import get_user, unban_user
from config import CREATOR_ID, SUPPORT_USERNAME

class BanCheckMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        user_obj = data.get("event_from_user")
        if not user_obj or user_obj.id == CREATOR_ID:
            return await handler(event, data)

        user = await get_user(user_obj.id)
        if user and user["ban_until"]:
            ban_val = user["ban_until"]
            is_banned = False
            time_text = "Навсегда"

            if ban_val == "PERMANENT":
                is_banned = True
            else:
                ban_dt = datetime.fromisoformat(ban_val)
                if datetime.now() < ban_dt:
                    is_banned = True
                    time_text = f"до {ban_dt.strftime('%d.%m.%Y %H:%M')}"
                else:
                    await unban_user(user_obj.id)

            if is_banned:
                ban_msg = (
                    f"⛔ <b>Вы заблокированы в Global Games.</b>\n"
                    f"⏳ Срок: <b>{time_text}</b>\n"
                    f"⚠️ Варны: <b>{user['warns']}/3</b>\n\n"
                    f"По вопросам разблокировки обращайтесь к создателю: {SUPPORT_USERNAME}"
                )
                if isinstance(event, Message):
                    await event.answer(ban_msg, parse_mode="HTML")
                elif isinstance(event, CallbackQuery):
                    await event.answer("⛔ Ваш аккаунт заблокирован!", show_alert=True)
                    await event.message.answer(ban_msg, parse_mode="HTML")
                return

        return await handler(event, data)
              
