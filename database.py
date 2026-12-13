import aiosqlite
import secrets
import string
from datetime import datetime, timedelta
from config import START_BALANCE, CREATOR_ID, MAX_WARNS

DB_NAME = "global_games.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                balance INTEGER DEFAULT 0,
                games_played INTEGER DEFAULT 0,
                warns INTEGER DEFAULT 0,
                ban_until TEXT,
                is_admin INTEGER DEFAULT 0,
                reg_date TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS checks (
                check_id TEXT PRIMARY KEY,
                creator_id INTEGER,
                amount INTEGER,
                activations_left INTEGER,
                password TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS check_activations (
                check_id TEXT,
                user_id INTEGER,
                PRIMARY KEY (check_id, user_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS promocodes (
                code TEXT PRIMARY KEY,
                amount INTEGER,
                activations_left INTEGER
            )
        """)
        await db.commit()

async def register_user(user_id: int, username: str, full_name: str):
    clean_username = username.lower().lstrip("@") if username else ""
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        is_admin = 1 if user_id == CREATOR_ID else 0
        if not row:
            now = datetime.now().strftime("%d.%m.%Y %H:%M")
            await db.execute(
                """INSERT INTO users (user_id, username, full_name, balance, is_admin, reg_date)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, clean_username, full_name, START_BALANCE, is_admin, now)
            )
        else:
            await db.execute(
                "UPDATE users SET username = ?, full_name = ? WHERE user_id = ?",
                (clean_username, full_name, user_id)
            )
        await db.commit()

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return await cursor.fetchone()

async def find_user_by_query(query: str):
    clean_q = query.strip().lower().lstrip("@")
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        if clean_q.isdigit():
            cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (int(clean_q),))
        else:
            cursor = await db.execute("SELECT * FROM users WHERE username = ?", (clean_q,))
        return await cursor.fetchone()

async def is_user_admin(user_id: int) -> bool:
    if user_id == CREATOR_ID:
        return True
    user = await get_user(user_id)
    return bool(user and user["is_admin"] == 1)

async def update_balance(user_id: int, delta: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (delta, user_id))
        await db.commit()

async def get_top_players(limit: int = 10):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT full_name, username, balance FROM users WHERE ban_until IS NULL ORDER BY balance DESC LIMIT ?",
            (limit,)
        )
        return await cursor.fetchall()

async def get_global_stats():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT COUNT(*), SUM(balance) FROM users")
        count, total_gg = await cursor.fetchone()
        return count or 0, total_gg or 0

async def get_all_user_ids():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT user_id FROM users")
        rows = await cursor.fetchall()
        return [r[0] for r in rows]

# --- ВАРНЫ, БАНЫ И АДМИНЫ ---

async def add_warn(user_id: int):
    user = await get_user(user_id)
    if not user:
        return None
    new_warns = user["warns"] + 1
    ban_until = user["ban_until"]
    if new_warns >= MAX_WARNS:
        ban_until = "PERMANENT"
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE users SET warns = ?, ban_until = ? WHERE user_id = ?",
            (new_warns, ban_until, user_id)
        )
        await db.commit()
    return new_warns, ban_until == "PERMANENT"

async def clear_warns(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET warns = 0 WHERE user_id = ?", (user_id,))
        await db.commit()

async def ban_user(user_id: int, hours: int):
    if hours <= 0:
        ban_str = "PERMANENT"
    else:
        ban_str = (datetime.now() + timedelta(hours=hours)).isoformat()
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET ban_until = ? WHERE user_id = ?", (ban_str, user_id))
        await db.commit()
    return ban_str

async def unban_user(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET ban_until = NULL WHERE user_id = ?", (user_id,))
        await db.commit()

async def toggle_admin(user_id: int):
    user = await get_user(user_id)
    if not user:
        return None
    new_status = 0 if user["is_admin"] == 1 else 1
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET is_admin = ? WHERE user_id = ?", (new_status, user_id))
        await db.commit()
    return new_status == 1

# --- ЧЕКИ ---

def _generate_check_id(length: int = 10) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))

async def create_check(creator_id: int, amount: int, activations: int, password: str | None) -> str:
    check_id = _generate_check_id()
    total_cost = amount * activations
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (total_cost, creator_id))
        await db.execute(
            "INSERT INTO checks (check_id, creator_id, amount, activations_left, password) VALUES (?, ?, ?, ?, ?)",
            (check_id, creator_id, amount, activations, password)
        )
        await db.commit()
    return check_id

async def get_check(check_id: str):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM checks WHERE check_id = ?", (check_id,))
        return await cursor.fetchone()

async def get_user_checks(creator_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM checks WHERE creator_id = ? AND activations_left > 0",
            (creator_id,)
        )
        return await cursor.fetchall()

async def cancel_check(check_id: str, creator_id: int) -> int:
    check = await get_check(check_id)
    if not check or check["creator_id"] != creator_id or check["activations_left"] <= 0:
        return 0
    refund = check["amount"] * check["activations_left"]
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM checks WHERE check_id = ?", (check_id,))
        await db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (refund, creator_id))
        await db.commit()
    return refund

async def activate_check(check_id: str, user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM checks WHERE check_id = ?", (check_id,))
        check = await cursor.fetchone()
        if not check or check["activations_left"] <= 0:
            return False, "Чек не найден или все активации уже закончились."
        if check["creator_id"] == user_id:
            return False, "Нельзя активировать собственный чек."

        act_cursor = await db.execute(
            "SELECT 1 FROM check_activations WHERE check_id = ? AND user_id = ?",
            (check_id, user_id)
        )
        if await act_cursor.fetchone():
            return False, "Ты уже активировал этот чек ранее."

        await db.execute(
            "INSERT INTO check_activations (check_id, user_id) VALUES (?, ?)",
            (check_id, user_id)
        )
        await db.execute(
            "UPDATE checks SET activations_left = activations_left - 1 WHERE check_id = ?",
            (check_id,)
        )
        await db.execute(
            "UPDATE users SET balance = balance + ? WHERE user_id = ?",
            (check["amount"], user_id)
        )
        await db.commit()
        return True, check["amount"]

# --- ПРОМОКОДЫ ---

async def create_promocode(code: str, amount: int, activations: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR REPLACE INTO promocodes (code, amount, activations_left) VALUES (?, ?, ?)",
            (code.upper(), amount, activations)
        )
        await db.commit()
  
