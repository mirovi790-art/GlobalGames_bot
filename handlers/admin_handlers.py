from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from database import (
    is_user_admin, get_global_stats, find_user_by_query, create_promocode,
    update_balance, add_warn, clear_warns, ban_user, unban_user,
    toggle_admin, get_all_user_ids
)
from keyboards import get_admin_panel_kb, get_cancel_kb
from states import AdminStates
from config import CREATOR_ID, CURRENCY, MAX_WARNS

router = Router()

@router.message(F.text == "⚙️ Панель управления")
async def open_admin_panel(message: Message, state: FSMContext):
    await state.clear()
    if not await is_user_admin(message.from_user.id):
        return

    is_creator = (message.from_user.id == CREATOR_ID)
    role_name = "Создатель 👑" if is_creator else "Администратор 👮"
    await message.answer(
        f"⚙️ <b>Панель управления Global Games</b>\nВаша роль: <b>{role_name}</b>",
        reply_markup=get_admin_panel_kb(is_creator=is_creator),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "adm_stats")
async def show_admin_stats(callback: CallbackQuery):
    if not await is_user_admin(callback.from_user.id):
        return
    count, total_gg = await get_global_stats()
    await callback.message.answer(
        f"📊 <b>Статистика Global Games:</b>\n\n"
        f"👥 Всего игроков: <b>{count}</b>\n"
        f"💰 Всего монет в обороте: <b>{total_gg} {CURRENCY}</b>",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "adm_search")
async def start_user_search(callback: CallbackQuery, state: FSMContext):
    if not await is_user_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_search_user)
    await callback.message.answer(
        "🔍 Введите <b>@username</b> или цифровой <b>ID</b> игрока:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_search_user)
async def process_user_search(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    await state.clear()
    if not user:
        await message.answer("❌ Игрок не найден.")
        return

    ban_status = "Нет" if not user["ban_until"] else ("Навсегда" if user["ban_until"] == "PERMANENT" else f"До {user['ban_until']}")
    role = "Создатель" if user["user_id"] == CREATOR_ID else ("Админ" if user["is_admin"] else "Игрок")
    uname = f"@{user['username']}" if user["username"] else "Нет"

    text = (
        f"📋 <b>Досье игрока:</b>\n\n"
        f"👤 Имя: <b>{user['full_name']}</b> ({uname})\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"🎖 Роль: <b>{role}</b>\n"
        f"💰 Баланс: <b>{user['balance']} {CURRENCY}</b>\n"
        f"🎮 Игр сыграно: <b>{user['games_played']}</b>\n"
        f"⚠️ Варны: <b>{user['warns']}/{MAX_WARNS}</b>\n"
        f"🔨 Бан: <b>{ban_status}</b>\n"
        f"📅 Регистрация: {user['reg_date']}"
    )
    await message.answer(text, parse_mode="HTML")

@router.callback_query(F.data == "adm_promo")
async def start_promo_create(callback: CallbackQuery, state: FSMContext):
    if not await is_user_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_promo_code)
    await callback.message.answer(
        "🎟 Введите название нового промокода (например, <code>GG2026</code>):",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_promo_code)
async def process_promo_code(message: Message, state: FSMContext):
    await state.update_data(code=message.text.strip().upper())
    await state.set_state(AdminStates.waiting_promo_amount)
    await message.answer(f"💰 Введите награду по промокоду в {CURRENCY}:", reply_markup=get_cancel_kb())

@router.message(AdminStates.waiting_promo_amount)
async def process_promo_amount(message: Message, state: FSMContext):
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите число больше 0:")
        return
    await state.update_data(amount=int(message.text))
    await state.set_state(AdminStates.waiting_promo_activations)
    await message.answer("👥 Введите количество активаций промокода:", reply_markup=get_cancel_kb())

@router.message(AdminStates.waiting_promo_activations)
async def process_promo_activations(message: Message, state: FSMContext):
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите число больше 0:")
        return
    data = await state.get_data()
    await state.clear()
    await create_promocode(data["code"], data["amount"], int(message.text))
    await message.answer(
        f"✅ Промокод <code>{data['code']}</code> создан!\n"
        f"Награда: <b>{data['amount']} {CURRENCY}</b> | Активаций: <b>{message.text}</b>\n"
        "<i>(Игроки смогут активировать его в окне Global Games play)</i>",
        parse_mode="HTML"
    )

@router.callback_query(F.data == "crt_balance")
async def start_crt_balance(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_balance_user)
    await callback.message.answer(
        "💰 Введите <b>@username</b> или <b>ID</b> игрока для изменения баланса:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_balance_user)
async def process_crt_balance_user(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    if not user:
        await message.answer("❌ Игрок не найден. Попробуйте снова:", reply_markup=get_cancel_kb())
        return
    await state.update_data(target_id=user["user_id"], target_name=user["full_name"])
    await state.set_state(AdminStates.waiting_balance_amount)
    await message.answer(
        f"Игрок: <b>{user['full_name']}</b> (Баланс: {user['balance']} {CURRENCY}).\n"
        f"Введите сумму для начисления (например, <code>5000</code>) или со знаком минус для списания (<code>-2000</code>):",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )

@router.message(AdminStates.waiting_balance_amount)
async def process_crt_balance_amount(message: Message, state: FSMContext):
    try:
        delta = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Введите целое число (например: 5000 или -5000):")
        return

    data = await state.get_data()
    await state.clear()
    await update_balance(data["target_id"], delta)
    await message.answer(
        f"✅ Баланс игрока <b>{data['target_name']}</b> изменен на <b>{delta:+} {CURRENCY}</b>.",
        parse_mode="HTML"
    )

@router.callback_query(F.data == "crt_warn")
async def start_crt_warn(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_warn_user)
    await callback.message.answer(
        "⚠️ Введите <b>@username</b> или <b>ID</b> игрока для выдачи варна:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_warn_user)
async def process_crt_warn(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    await state.clear()
    if not user:
        await message.answer("❌ Игрок не найден.")
        return
    warns, is_perm_banned = await add_warn(user["user_id"])
    if is_perm_banned:
        await message.answer(
            f"🔨 Игрок <b>{user['full_name']}</b> получил <b>3/3 варна</b> и заблокирован <b>навсегда</b>!",
            parse_mode="HTML"
        )
    else:
        await message.answer(
            f"⚠️ Игроку <b>{user['full_name']}</b> выдан варн. Текущий счетчик: <b>{warns}/{MAX_WARNS}</b>.",
            parse_mode="HTML"
        )

@router.callback_query(F.data == "crt_unwarn")
async def start_crt_unwarn(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_unwarn_user)
    await callback.message.answer(
        "🛡 Введите <b>@username</b> или <b>ID</b> игрока для обнуления варнов:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_unwarn_user)
async def process_crt_unwarn(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    await state.clear()
    if not user:
        await message.answer("❌ Игрок не найден.")
        return
    await clear_warns(user["user_id"])
    await message.answer(f"✅ Все варны игрока <b>{user['full_name']}</b> сняты (0/3).", parse_mode="HTML")

@router.callback_query(F.data == "crt_ban")
async def start_crt_ban(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_ban_user)
    await callback.message.answer(
        "🔨 Введите <b>@username</b> или <b>ID</b> игрока для бана:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_ban_user)
async def process_crt_ban_user(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    if not user:
        await message.answer("❌ Игрок не найден.")
        return
    await state.update_data(target_id=user["user_id"], target_name=user["full_name"])
    await state.set_state(AdminStates.waiting_ban_hours)
    await message.answer(
        "⏳ Введите срок бана в <b>часах</b> (например, <code>24</code>) или введите <code>0</code> для бана <b>навсегда</b>:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )

@router.message(AdminStates.waiting_ban_hours)
sent_count = 0
for uid in user_ids:
try:
await message.bot.send_message(uid, message.text, parse_mode="HTML")
sent_count += 1
except Exception:
pass
await message.answer(
f"✅ Рассылка завершена! Сообщение получили {sent_count} из {len(user_ids)} игроков.",
parse_mode="HTML"
  )
