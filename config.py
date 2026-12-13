import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER")
CREATOR_ID = 7883953756
SUPPORT_USERNAME = "@Dimo0nchik"

CURRENCY = "GG"
START_BALANCE = 10000
MAX_WARNS = 3
