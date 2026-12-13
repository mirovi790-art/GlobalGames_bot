from aiogram.fsm.state import State, StatesGroup

class CheckCreateStates(StatesGroup):
    waiting_amount = State()
    waiting_activations = State()
    waiting_password = State()

class CheckActivateStates(StatesGroup):
    waiting_password = State()

class AdminStates(StatesGroup):
    waiting_search_user = State()
    waiting_promo_code = State()
    waiting_promo_amount = State()
    waiting_promo_activations = State()
    
    # Состояния только для Создателя
    waiting_balance_user = State()
    waiting_balance_amount = State()
    waiting_warn_user = State()
    waiting_unwarn_user = State()
    waiting_ban_user = State()
    waiting_ban_hours = State()
    waiting_unban_user = State()
    waiting_admin_id = State()
    waiting_broadcast_text = State()
