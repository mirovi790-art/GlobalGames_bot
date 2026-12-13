from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def get_main_menu(is_admin: bool = False) -> ReplyKeyboardMarkup:
    keyboard = [
        [KeyboardButton(text="🎮 Global Games play")],
        [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="🎫 Чеки")],
        [KeyboardButton(text="🏆 Топ игроков"), KeyboardButton(text="📜 Команды")],
        [KeyboardButton(text="ℹ️ Правила"), KeyboardButton(text="🆘 Помощь")]
    ]
    if is_admin:
        keyboard.append([KeyboardButton(text="⚙️ Панель управления")])
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_checks_menu() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="➕ Создать чек", callback_data="check_create")],
        [InlineKeyboardButton(text="📋 Мои активные чеки", callback_data="check_my_list")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_skip_password_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔓 Без пароля", callback_data="check_no_pass")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_fsm")]
    ])

def get_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_fsm")]
    ])

def get_admin_panel_kb(is_creator: bool = False) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="📊 Статистика клуба", callback_data="adm_stats")],
        [InlineKeyboardButton(text="🔍 Поиск игрока", callback_data="adm_search")],
        [InlineKeyboardButton(text="🎟 Создать промокод", callback_data="adm_promo")]
    ]
    if is_creator:
        buttons.extend([
            [InlineKeyboardButton(text="💰 Выдать / Списать GG", callback_data="crt_balance")],
            [
                InlineKeyboardButton(text="⚠️ Выдать варн", callback_data="crt_warn"),
                InlineKeyboardButton(text="🛡 Снять варны", callback_data="crt_unwarn")
            ],
            [
                InlineKeyboardButton(text="🔨 Забанить", callback_data="crt_ban"),
                InlineKeyboardButton(text="🔓 Разбанить", callback_data="crt_unban")
            ],
            [InlineKeyboardButton(text="👮 Админы (Назначить/Снять)", callback_data="crt_admins")],
            [InlineKeyboardButton(text="📢 Рассылка всем", callback_data="crt_broadcast")]
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

