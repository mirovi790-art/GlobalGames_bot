from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from database import (
    find_user_by_query, update_balance, add_warn, clear_warns,
    ban_user, unban_user, toggle_admin, get_all_user_ids
)
from keyboards import get_cancel_kb
from states import AdminStates
from config import CREATOR_ID, CURRENCY, MAX_WARNS

router = Router()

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
async def process_crt_ban_hours(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите число часов (или 0 для вечного бана):")
        return
    hours = int(message.text)
    data = await state.get_data()
    await state.clear()
    await ban_user(data["target_id"], hours)
    term = "навсегда" if hours == 0 else f"на {hours} ч."
    await message.answer(f"🔨 Игрок <b>{data['target_name']}</b> заблокирован <b>{term}</b>.", parse_mode="HTML")

@router.callback_query(F.data == "crt_unban")
async def start_crt_unban(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_unban_user)
    await callback.message.answer(
        "🔓 Введите <b>@username</b> или <b>ID</b> игрока для разбана:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_unban_user)
async def process_crt_unban(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    await state.clear()
    if not user:
        await message.answer("❌ Игрок не найден.")
        return
    await unban_user(user["user_id"])
    await message.answer(f"🔓 Игрок <b>{user['full_name']}</b> успешно разблокирован.", parse_mode="HTML")

@router.callback_query(F.data == "crt_admins")
async def start_crt_admins(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_admin_id)
    await callback.message.answer(
        "👮 Введите <b>@username</b> или <b>ID</b> игрока, чтобы выдать или забрать права администратора:",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_admin_id)
async def process_crt_admins(message: Message, state: FSMContext):
    user = await find_user_by_query(message.text)
    await state.clear()
    if not user:
        await message.answer("❌ Игрок не найден в базе.")
        return
    if user["user_id"] == CREATOR_ID:
        await message.answer("❌ Нельзя снять права с Создателя.")
        return
    became_admin = await toggle_admin(user["user_id"])
    status_str = "назначен Администратором 👮" if became_admin else "снят с поста Администратора"
    await message.answer(f"✅ Игрок <b>{user['full_name']}</b> {status_str}.", parse_mode="HTML")

@router.callback_query(F.data == "crt_broadcast")
async def start_crt_broadcast(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != CREATOR_ID:
        return
    await state.set_state(AdminStates.waiting_broadcast_text)
    await callback.message.answer("📢 Введите текст сообщения для рассылки всем игрокам клуба:", reply_markup=get_cancel_kb())
    await callback.answer()

@router.message(AdminStates.waiting_broadcast_text)
async def process_crt_broadcast(message: Message, state: FSMContext):
    await state.clear()
    user_ids = await get_all_user_ids()
    sent_count = 0
    for uid in user_ids:
        try:
            await message.bot.send_message(uid, message.text, parse_mode="HTML")
            sent_count += 1
        except Exception:
            pass
    await message.answer(
        f"✅ Рассылка завершена! Сообщение получили <b>{sent_count}</b> из {len(user_ids)} игроков.",
        parse_mode="HTML"
    )
