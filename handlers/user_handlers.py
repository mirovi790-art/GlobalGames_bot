import re
from aiogram import Router, F
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from database import (
    register_user, get_user, is_user_admin, get_top_players,
    find_user_by_query, update_balance, get_check, activate_check
)
from keyboards import get_main_menu, get_cancel_kb
from states import CheckActivateStates
from config import CURRENCY, MAX_WARNS, SUPPORT_USERNAME

router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    await register_user(
        user_id=message.from_user.id,
        username=message.from_user.username or "",
        full_name=message.from_user.full_name
    )
    admin_flag = await is_user_admin(message.from_user.id)

    # Проверяем, перешел ли игрок по ссылке-чеку
    args = command.args
    if args and args.startswith("check_"):
        check_id = args.replace("check_", "", 1)
        check = await get_check(check_id)
        if not check or check["activations_left"] <= 0:
            await message.answer(
                "❌ Этот чек недействителен или все его активации уже разобрали.",
                reply_markup=get_main_menu(admin_flag)
            )
            return

        if check["password"]:
            await state.update_data(check_id=check_id)
            await state.set_state(CheckActivateStates.waiting_password)
            await message.answer(
                f"🔐 Этот чек на <b>{check['amount']} {CURRENCY}</b> защищен паролем.\n"
                "Введите пароль для получения награды:",
                reply_markup=get_cancel_kb(),
                parse_mode="HTML"
            )
            return
        else:
            success, res = await activate_check(check_id, message.from_user.id)
            if success:
                await message.answer(
                    f"🎉 Чек активирован! На ваш баланс зачислено <b>+{res} {CURRENCY}</b>!",
                    reply_markup=get_main_menu(admin_flag),
                    parse_mode="HTML"
                )
            else:
                await message.answer(f"⚠️ {res}", reply_markup=get_main_menu(admin_flag))
            return

    welcome_text = (
        f"Добро пожаловать в <b>Global Games</b>, {message.from_user.first_name}! 🎉\n\n"
        f"На твой счет начислен стартовый капитал: <b>10 000 {CURRENCY}</b>.\n"
        "Используй кнопки меню ниже для управления балансом, создания чеков и запуска игр.\n\n"
        f"⚠️ <i>Важно: валюта {CURRENCY} является полностью виртуальной, не имеет реальной денежной ценности, "
        "не продается и не выводится. Играем исключительно ради удовольствия!</i>"
    )
    await message.answer(welcome_text, reply_markup=get_main_menu(admin_flag), parse_mode="HTML")

@router.message(CheckActivateStates.waiting_password)
async def process_check_password(message: Message, state: FSMContext):
    data = await state.get_data()
    check_id = data.get("check_id")
    check = await get_check(check_id)

    if not check or check["activations_left"] <= 0:
        await state.clear()
        await message.answer("❌ Чек больше недействителен.")
        return

    if message.text.strip() != check["password"]:
        await message.answer("❌ Неверный пароль! Попробуйте еще раз или нажмите «Отмена»:", reply_markup=get_cancel_kb())
        return

    await state.clear()
    success, res = await activate_check(check_id, message.from_user.id)
    if success:
        await message.answer(
            f"🎉 Пароль верный! Чек активирован, зачислено <b>+{res} {CURRENCY}</b>!",
            parse_mode="HTML"
        )
    else:
        await message.answer(f"⚠️ {res}")

@router.message(F.text == "🎮 Global Games play")
async def open_mini_app(message: Message):
    await message.answer(
        "🚧 <b>Global Games play готовится к запуску!</b>\n\n"
        "Именно здесь откроется наш мультяшный игровой зал с рулеткой, слотами, покером, дураком и колесом фортуны. "
        "Сейчас мы завершаем настройку кошелька и чеков, после чего сразу перейдем к созданию игр!",
        parse_mode="HTML"
    )

@router.message(F.text == "👤 Профиль")
async def show_profile(message: Message):
    user = await get_user(message.from_user.id)
    if not user:
        return
    uname = f"@{user['username']}" if user["username"] else "Не установлен"
    text = (
        f"👤 <b>Профиль игрока Global Games</b>\n\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"📛 Никнейм: {uname}\n"
        f"💰 Баланс: <b>{user['balance']} {CURRENCY}</b>\n"
        f"🎮 Сыграно игр: <b>{user['games_played']}</b>\n"
        f"⚠️ Предупреждения: <b>{user['warns']}/{MAX_WARNS}</b>\n"
        f"📅 В клубе с: {user['reg_date']}"
    )
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "🏆 Топ игроков")
async def show_top(message: Message):
    top = await get_top_players(10)
    text = f"🏆 <b>Топ-10 игроков Global Games ({CURRENCY}):</b>\n\n"
    for idx, u in enumerate(top, 1):
        medal = "🥇" if idx == 1 else "🥈" if idx == 2 else "🥉" if idx == 3 else f"{idx}."
        text += f"{medal} <b>{u['full_name']}</b> — {u['balance']} {CURRENCY}\n"
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "📜 Команды")
async def show_commands(message: Message):
    text = (
        "📜 <b>Сводка команд и функций бота:</b>\n\n"
        f"💸 <b>Перевод игроку:</b>\n"
        f"Напиши в чат с ботом: <code>перевод @username сумма</code>\n"
        f"<i>Пример:</i> <code>перевод @Dimo0nchik 500</code>\n\n"
        "🎫 <b>Чеки (Кнопка «Чеки»):</b>\n"
        "Позволяют упаковать свои GG в подарочную ссылку с лимитом активаций и паролем, чтобы отправить другу или разыграть в чате.\n\n"
        "🎮 <b>Global Games play:</b>\n"
        "Запуск основного игрового приложения со всеми играми и турнирами."
    )
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "ℹ️ Правила")
async def show_rules(message: Message):
    text = (
        "ℹ️ <b>Правила клуба Global Games:</b>\n\n"
        f"1. Валюта <b>{CURRENCY}</b> является исключительно виртуальной. Покупка или продажа {CURRENCY} за реальные деньги строго запрещена.\n"
        "2. Запрещено использование багов, мультиаккаунтов для обхода лимитов и оскорбление участников.\n"
        f"3. За нарушение правил выдаются предупреждения (варны). При получении <b>{MAX_WARNS}/3 варнов</b> аккаунт блокируется навсегда."
    )
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "🆘 Помощь")
async def show_help(message: Message):
    text = (
        "🆘 <b>Техническая поддержка Global Games</b>\n\n"
        "Если у тебя возникли вопросы по работе бота, нашлась ошибка или нужно решить проблему с аккаунтом — "
        f"пиши напрямую создателю проекта: {SUPPORT_USERNAME}"
    )
    await message.answer(text, parse_mode="HTML")

# Текстовая команда: перевод @username сумма
@router.message(F.text.lower().startswith("перевод "))
async def transfer_gg(message: Message):
    match = re.match(r"^перевод\s+(@?\w+)\s+(\d+)$", message.text.strip(), re.IGNORECASE)
    if not match:
        await message.answer(
            "❌ Неверный формат команды.\n"
            "Используйте: <code>перевод @username сумма</code>\n"
            "Пример: <code>перевод @durov 1000</code>",
            parse_mode="HTML"
        )
        return

    target_query = match.group(1)
    amount = int(match.group(2))

    if amount <= 0:
        await message.answer("❌ Сумма перевода должна быть больше 0.")
        return

    sender = await get_user(message.from_user.id)
    if not sender or sender["balance"] < amount:
        await message.answer(f"❌ Недостаточно {CURRENCY} на балансе.")
        return

    recipient = await find_user_by_query(target_query)
    if not recipient:
        await message.answer("❌ Игрок с таким юзернеймом не найден в базе бота. Он должен хотя бы раз нажать /start.")
        return

    if recipient["user_id"] == sender["user_id"]:
        await message.answer("❌ Нельзя переводить монеты самому себе.")
        return

    await update_balance(sender["user_id"], -amount)
    await update_balance(recipient["user_id"], amount)

    await message.answer(
        f"✅ Перевод выполнен!\n"
        f"💸 Отправлено: <b>{amount} {CURRENCY}</b>\n"
        f"👤 Получатель: <b>{recipient['full_name']}</b>",
        parse_mode="HTML"
    )

    try:
        sender_name = f"@{sender['username']}" if sender["username"] else sender["full_name"]
        await message.bot.send_message(
            recipient["user_id"],
            f"💰 Вы получили перевод <b>+{amount} {CURRENCY}</b> от игрока {sender_name}!",
            parse_mode="HTML"
        )
    except Exception:
        pass
          
