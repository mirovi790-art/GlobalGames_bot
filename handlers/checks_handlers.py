from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from database import get_user, create_check, get_user_checks, cancel_check
from keyboards import get_checks_menu, get_skip_password_kb, get_cancel_kb
from states import CheckCreateStates
from config import CURRENCY

router = Router()

@router.callback_query(F.data == "cancel_fsm")
async def cancel_any_fsm(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Действие отменено.")
    await callback.answer()

@router.message(F.text == "🎫 Чеки")
async def open_checks_menu(message: Message, state: FSMContext):
    await state.clear()
    user = await get_user(message.from_user.id)
    await message.answer(
        f"🎫 <b>Система чеков Global Games</b>\n\n"
        f"Твой баланс: <b>{user['balance']} {CURRENCY}</b>\n"
        "Создай чек на любую сумму, задай количество активаций и пароль — бот выдаст ссылку, "
        "по которой игроки смогут забрать награду.",
        reply_markup=get_checks_menu(),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "check_create")
async def start_check_create(callback: CallbackQuery, state: FSMContext):
    await state.set_state(CheckCreateStates.waiting_amount)
    await callback.message.edit_text(
        f"1️⃣ Введите сумму <b>одной активации</b> чека в {CURRENCY} (целое число):",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(CheckCreateStates.waiting_amount)
async def process_check_amount(message: Message, state: FSMContext):
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите корректное число больше 0:", reply_markup=get_cancel_kb())
        return

    amount = int(message.text)
    user = await get_user(message.from_user.id)
    if user["balance"] < amount:
        await message.answer(f"❌ У вас недостаточно {CURRENCY}. Ваш баланс: {user['balance']} {CURRENCY}.")
        return

    await state.update_data(amount=amount)
    await state.set_state(CheckCreateStates.waiting_activations)
    await message.answer(
        "2️⃣ Введите <b>количество активаций</b> (сколько человек смогут забрать этот чек):",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )

@router.message(CheckCreateStates.waiting_activations)
async def process_check_activations(message: Message, state: FSMContext):
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите целое число активаций больше 0:", reply_markup=get_cancel_kb())
        return

    activations = int(message.text)
    data = await state.get_data()
    total_cost = data["amount"] * activations
    user = await get_user(message.from_user.id)

    if user["balance"] < total_cost:
        await message.answer(
            f"❌ Для создания такого чека нужно <b>{total_cost} {CURRENCY}</b>, "
            f"а у вас <b>{user['balance']} {CURRENCY}</b>.\nВведите меньшее количество активаций:",
            reply_markup=get_cancel_kb(),
            parse_mode="HTML"
        )
        return

    await state.update_data(activations=activations)
    await state.set_state(CheckCreateStates.waiting_password)
    await message.answer(
        "3️⃣ Введите <b>пароль</b> для чека или нажмите кнопку «Без пароля»:",
        reply_markup=get_skip_password_kb(),
        parse_mode="HTML"
    )

@router.callback_query(CheckCreateStates.waiting_password, F.data == "check_no_pass")
async def finalize_check_no_pass(callback: CallbackQuery, state: FSMContext):
    await _finish_check_creation(callback.message, callback.from_user.id, state, password=None)
    await callback.answer()

@router.message(CheckCreateStates.waiting_password)
async def finalize_check_with_pass(message: Message, state: FSMContext):
    password = message.text.strip()
    await _finish_check_creation(message, message.from_user.id, state, password=password)

async def _finish_check_creation(message: Message, user_id: int, state: FSMContext, password: str | None):
    data = await state.get_data()
    amount = data["amount"]
    activations = data["activations"]
    await state.clear()

    check_id = await create_check(user_id, amount, activations, password)
    bot_info = await message.bot.get_me()
    link = f"https://t.me{bot_info.username}?start=check_{check_id}"

    pass_status = f"🔐 Пароль: <code>{password}</code>" if password else "🔓 Без пароля"
    text = (
        f"✅ <b>Чек успешно создан!</b>\n\n"
        f"💰 Сумма активации: <b>{amount} {CURRENCY}</b>\n"
        f"👥 Активаций: <b>{activations}</b> (списано {amount * activations} {CURRENCY})\n"
        f"{pass_status}\n\n"
        f"🔗 <b>Ссылка для получения:</b>\n<code>{link}</code>"
    )
    await message.answer(text, parse_mode="HTML")

@router.callback_query(F.data == "check_my_list")
async def list_my_checks(callback: CallbackQuery):
    checks = await get_user_checks(callback.from_user.id)
    if not checks:
        await callback.answer("У вас нет активных чеков.", show_alert=True)
        return

    bot_info = await callback.message.bot.get_me()
    buttons = []
    text = "📋 <b>Ваши активные чеки:</b>\n\n"

    for c in checks:
        link = f"https://t.me{bot_info.username}?start=check_{c['check_id']}"
        text += f"• <b>{c['amount']} {CURRENCY}</b> (осталось: {c['activations_left']}) — <code>{link}</code>\n"
        buttons.append([
            InlineKeyboardButton(
                text=f"❌ Отменить чек на {c['amount']} {CURRENCY} (вернуть {c['amount'] * c['activations_left']} {CURRENCY})",
                callback_data=f"delcheck_{c['check_id']}"
            )
        ])

    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("delcheck_"))
async def delete_my_check(callback: CallbackQuery):
    check_id = callback.data.split("_", 1)[1]
    refund = await cancel_check(check_id, callback.from_user.id)
    if refund > 0:
        await callback.message.edit_text(f"✅ Чек отменен. На ваш баланс возвращено <b>{refund} {CURRENCY}</b>.", parse_mode="HTML")
    else:
        await callback.answer("Чек уже неактивен.", show_alert=True)
      
