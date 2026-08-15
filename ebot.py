import asyncio
import html
import random
import sqlite3

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)


# ============================================================
# НАСТРОЙКИ
# ============================================================

BOT_TOKEN = "8797524400:AAGC45ld5yOGIwWpSEQ7Ru76cpiBQjmMjpU"

# Telegram ID ROOT-пользователей
ROOT_IDS = {
    6985350778,
}

# Стартовый виртуальный баланс
START_BALANCE = 1000.0

CURRENCY = "€"


# ============================================================
# БАЗА ДАННЫХ
# ============================================================

db = sqlite3.connect(
    "euro.db",
    check_same_thread=False
)

db.row_factory = sqlite3.Row

cursor = db.cursor()


cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT NOT NULL,
    balance REAL NOT NULL DEFAULT 1000,
    is_admin INTEGER NOT NULL DEFAULT 0,
    is_banned INTEGER NOT NULL DEFAULT 0,
    unlimited INTEGER NOT NULL DEFAULT 0
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS roulette_bets (
    user_id INTEGER PRIMARY KEY,
    amount REAL NOT NULL,
    color TEXT NOT NULL
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS promocodes (
    code TEXT PRIMARY KEY,
    amount REAL NOT NULL,
    uses_left INTEGER NOT NULL
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS promo_uses (
    user_id INTEGER NOT NULL,
    code TEXT NOT NULL,
    PRIMARY KEY (user_id, code)
)
""")


db.commit()


# ============================================================
# BOT
# ============================================================

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML
    )
)

dp = Dispatcher()


# ============================================================
# АКТИВНЫЕ ИГРЫ ДЖОКЕРА
# ============================================================

joker_games = {}


# ============================================================
# ПОЛЬЗОВАТЕЛИ
# ============================================================

def create_or_update_user(user):

    cursor.execute(
        """
        SELECT user_id
        FROM users
        WHERE user_id = ?
        """,
        (user.id,)
    )

    existing = cursor.fetchone()

    if existing is None:

        cursor.execute(
            """
            INSERT INTO users
            (
                user_id,
                username,
                first_name,
                balance
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                user.id,
                user.username,
                user.first_name or "Игрок",
                START_BALANCE
            )
        )

    else:

        cursor.execute(
            """
            UPDATE users
            SET username = ?,
                first_name = ?
            WHERE user_id = ?
            """,
            (
                user.username,
                user.first_name or "Игрок",
                user.id
            )
        )

    db.commit()


def get_balance(user_id):

    cursor.execute(
        """
        SELECT balance
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return 0.0

    return float(row["balance"])


def set_balance(user_id, amount):

    cursor.execute(
        """
        UPDATE users
        SET balance = ?
        WHERE user_id = ?
        """,
        (
            amount,
            user_id
        )
    )

    db.commit()


def add_balance(user_id, amount):

    current = get_balance(user_id)

    set_balance(
        user_id,
        current + amount
    )


def remove_balance(user_id, amount):

    current = get_balance(user_id)

    if current < amount:
        return False

    set_balance(
        user_id,
        current - amount
    )

    return True


def user_exists(user_id):

    cursor.execute(
        """
        SELECT user_id
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    )

    return cursor.fetchone() is not None


def is_root(user_id):

    return user_id in ROOT_IDS


def is_admin(user_id):

    if is_root(user_id):
        return True

    cursor.execute(
        """
        SELECT is_admin
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row["is_admin"])


def is_banned(user_id):

    cursor.execute(
        """
        SELECT is_banned
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row["is_banned"])


def is_unlimited(user_id):

    cursor.execute(
        """
        SELECT unlimited
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row["unlimited"])


# ============================================================
# ФОРМАТИРОВАНИЕ
# ============================================================

def format_money(amount):

    if amount == int(amount):
        return f"{int(amount):,}".replace(",", " ")

    return (
        f"{amount:,.2f}"
        .replace(",", " ")
        .replace(".", ",")
    )


def parse_amount(value):

    try:

        value = value.replace(",", ".")

        amount = float(value)

        if amount <= 0:
            return None

        return amount

    except (ValueError, TypeError):

        return None


def get_user_name(user):

    name = html.escape(
        user.first_name or "Игрок"
    )

    return (
        f'<a href="tg://user?id={user.id}">'
        f'{name}'
        f'</a>'
    )


def get_db_user_name(row):

    name = html.escape(
        row["first_name"] or "Игрок"
    )

    return name


# ============================================================
# ПРОВЕРКА ДОСТУПА
# ============================================================

async def check_access(message):

    create_or_update_user(
        message.from_user
    )

    if is_banned(message.from_user.id):

        await message.answer(
            "🚫 Доступ запрещён."
        )

        return False

    return True


# ============================================================
# /START
# ============================================================

@dp.message(CommandStart())
async def start_handler(message: Message):

    create_or_update_user(
        message.from_user
    )

    # Приветствия пока нет.
    return


# ============================================================
# БАЛАНС
# ============================================================

@dp.message(F.text.lower() == "б")
async def balance_handler(message: Message):

    if not await check_access(message):
        return

    name = html.escape(
        message.from_user.first_name or "Игрок"
    )

    balance = get_balance(
        message.from_user.id
    )

    await message.answer(
        f"<b>{name}</b>\n"
        f"💰 Баланс: "
        f"<b>{format_money(balance)} {CURRENCY}</b>"
    )


# ============================================================
# /топ
# ============================================================

@dp.message(F.text.lower() == "/топ")
async def top_handler(message: Message):

    if not await check_access(message):
        return

    cursor.execute(
        """
        SELECT user_id,
               first_name,
               username,
               balance
        FROM users
        WHERE is_banned = 0
        ORDER BY balance DESC
        LIMIT 30
        """
    )

    users = cursor.fetchall()

    if not users:

        await message.answer(
            "Топ пока пуст."
        )

        return

    lines = [
        "🏆 <b>ТОП-30 EURO</b>",
        ""
    ]

    medals = {
        1: "🥇",
        2: "🥈",
        3: "🥉"
    }

    for position, user in enumerate(
        users,
        start=1
    ):

        if position in medals:
            prefix = medals[position]
        else:
            prefix = f"<b>{position}.</b>"

        name = get_db_user_name(user)

        lines.append(
            f"{prefix} {name} — "
            f"<b>{format_money(user['balance'])} €</b>"
        )

    await message.answer(
        "\n".join(lines)
    )


# ============================================================
# ROOT
# ============================================================

@dp.message(F.text == "/root")
async def root_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    await message.answer(
        """
🔧 <b>ROOT КОМАНДЫ</b>

💰 <b>БАЛАНСЫ:</b>
/addeuro [user_id] [сумма] - добавить евро
/seteuro [user_id] [сумма] - установить баланс
/alleuro [сумма] - установить всем баланс

👥 <b>ПОЛЬЗОВАТЕЛИ:</b>
/addadm [user_id] - добавить админа
/rmadm [user_id] - убрать админа
/ban [user_id] - забанить
/unban [user_id] - разбанить
/lm [user_id] - переключить безлимит
/юзеры - список всех пользователей

🎁 <b>ПРОМОКОДЫ:</b>
/genprom [КОД] [СУММА] [КОЛИЧЕСТВО] - создать промокод

📊 <b>ЧАТЫ:</b>
/админ - показать админ команды
/root - показать рут команды
"""
    )


# ============================================================
# /addeuro
# ============================================================

@dp.message(F.text.startswith("/addeuro"))
async def add_euro_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 3:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    amount = parse_amount(parts[2])

    if amount is None:
        return

    if not user_exists(user_id):
        return

    add_balance(
        user_id,
        amount
    )

    await message.answer(
        f"💰 Добавлено: "
        f"<b>{format_money(amount)} €</b>\n"
        f"👤 ID: <code>{user_id}</code>"
    )


# ============================================================
# /seteuro
# ============================================================

@dp.message(F.text.startswith("/seteuro"))
async def set_euro_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 3:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    amount = parse_amount(parts[2])

    if amount is None:
        return

    if not user_exists(user_id):
        return

    set_balance(
        user_id,
        amount
    )

    await message.answer(
        f"💰 Баланс установлен: "
        f"<b>{format_money(amount)} €</b>\n"
        f"👤 ID: <code>{user_id}</code>"
    )


# ============================================================
# /alleuro
# ============================================================

@dp.message(F.text.startswith("/alleuro"))
async def all_euro_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    amount = parse_amount(parts[1])

    if amount is None:
        return

    cursor.execute(
        """
        UPDATE users
        SET balance = ?
        """,
        (amount,)
    )

    db.commit()

    await message.answer(
        f"💰 Баланс всем установлен: "
        f"<b>{format_money(amount)} €</b>"
    )


# ============================================================
# /addadm
# ============================================================

@dp.message(F.text.startswith("/addadm"))
async def add_admin_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    if not user_exists(user_id):
        return

    cursor.execute(
        """
        UPDATE users
        SET is_admin = 1
        WHERE user_id = ?
        """,
        (user_id,)
    )

    db.commit()

    await message.answer(
        f"👤 Администратор добавлен.\n"
        f"ID: <code>{user_id}</code>"
    )


# ============================================================
# /rmadm
# ============================================================

@dp.message(F.text.startswith("/rmadm"))
async def remove_admin_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    cursor.execute(
        """
        UPDATE users
        SET is_admin = 0
        WHERE user_id = ?
        """,
        (user_id,)
    )

    db.commit()

    await message.answer(
        f"👤 Администратор снят.\n"
        f"ID: <code>{user_id}</code>"
    )


# ============================================================
# /ban
# ============================================================

@dp.message(F.text.startswith("/ban"))
async def ban_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    cursor.execute(
        """
        UPDATE users
        SET is_banned = 1
        WHERE user_id = ?
        """,
        (user_id,)
    )

    db.commit()

    await message.answer(
        f"🚫 Пользователь заблокирован.\n"
        f"ID: <code>{user_id}</code>"
    )


# ============================================================
# /unban
# ============================================================

@dp.message(F.text.startswith("/unban"))
async def unban_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    cursor.execute(
        """
        UPDATE users
        SET is_banned = 0
        WHERE user_id = ?
        """,
        (user_id,)
    )

    db.commit()

    await message.answer(
        f"✅ Пользователь разблокирован.\n"
        f"ID: <code>{user_id}</code>"
    )


# ============================================================
# /lm
# ============================================================

@dp.message(F.text.startswith("/lm"))
async def unlimited_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        return

    cursor.execute(
        """
        SELECT unlimited
        FROM users
        WHERE user_id = ?
        """,
        (user_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return

    new_value = 0 if row["unlimited"] else 1

    cursor.execute(
        """
        UPDATE users
        SET unlimited = ?
        WHERE user_id = ?
        """,
        (
            new_value,
            user_id
        )
    )

    db.commit()

    status = (
        "включён"
        if new_value
        else "выключен"
    )

    await message.answer(
        f"♾ Безлимит {status}.\n"
        f"ID: <code>{user_id}</code>"
    )


# ============================================================
# /юзеры
# ============================================================

@dp.message(F.text == "/юзеры")
async def users_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    cursor.execute(
        """
        SELECT user_id,
               first_name,
               username,
               balance,
               is_admin,
               is_banned,
               unlimited
        FROM users
        ORDER BY user_id
        """
    )

    users = cursor.fetchall()

    if not users:
        await message.answer(
            "Пользователей пока нет."
        )
        return

    # Telegram ограничивает размер сообщения,
    # поэтому отправляем пользователей частями.

    current_text = "👥 <b>ПОЛЬЗОВАТЕЛИ</b>\n\n"

    for user in users:

        name = html.escape(
            user["first_name"] or "Игрок"
        )

        username = (
            f"@{html.escape(user['username'])}"
            if user["username"]
            else "без username"
        )

        line = (
            f"👤 <b>{name}</b>\n"
            f"ID: <code>{user['user_id']}</code>\n"
            f"{username}\n"
            f"💰 {format_money(user['balance'])} €\n"
            f"🔧 Админ: "
            f"{'да' if user['is_admin'] else 'нет'}\n"
            f"🚫 Бан: "
            f"{'да' if user['is_banned'] else 'нет'}\n"
            f"♾ Безлимит: "
            f"{'да' if user['unlimited'] else 'нет'}\n\n"
        )

        if len(current_text) + len(line) > 3800:

            await message.answer(
                current_text
            )

            current_text = ""

        current_text += line

    if current_text:

        await message.answer(
            current_text
        )


# ============================================================
# /genprom
# ============================================================

@dp.message(F.text.startswith("/genprom"))
async def generate_promo_handler(message: Message):

    if not is_root(message.from_user.id):
        return

    parts = message.text.split()

    if len(parts) != 4:
        return

    code = parts[1].upper()

    amount = parse_amount(parts[2])

    try:
        quantity = int(parts[3])
    except ValueError:
        return

    if amount is None:
        return

    if quantity <= 0:
        return

    cursor.execute(
        """
        SELECT code
        FROM promocodes
        WHERE code = ?
        """,
        (code,)
    )

    if cursor.fetchone() is not None:

        await message.answer(
            "❌ Такой промокод уже существует."
        )

        return

    cursor.execute(
        """
        INSERT INTO promocodes
        (
            code,
            amount,
            uses_left
        )
        VALUES (?, ?, ?)
        """,
        (
            code,
            amount,
            quantity
        )
    )

    db.commit()

    await message.answer(
        f"🎁 Промокод создан!\n\n"
        f"Код: <code>{html.escape(code)}</code>\n"
        f"Сумма: <b>{format_money(amount)} €</b>\n"
        f"Количество: <b>{quantity}</b>"
    )


# ============================================================
# /promo
# ============================================================

@dp.message(F.text.startswith("/promo"))
async def promo_handler(message: Message):

    if not await check_access(message):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    code = parts[1].upper()

    user_id = message.from_user.id

    cursor.execute(
        """
        SELECT amount, uses_left
        FROM promocodes
        WHERE code = ?
        """,
        (code,)
    )

    promo = cursor.fetchone()

    if promo is None:
        await message.answer(
            "❌ Промокод не найден."
        )
        return

    if promo["uses_left"] <= 0:
        await message.answer(
            "❌ Промокод больше недоступен."
        )
        return

    cursor.execute(
        """
        SELECT user_id
        FROM promo_uses
        WHERE user_id = ?
        AND code = ?
        """,
        (
            user_id,
            code
        )
    )

    already_used = cursor.fetchone()

    if already_used is not None:
        await message.answer(
            "❌ Ты уже использовал этот промокод."
        )
        return

    amount = float(
        promo["amount"]
    )

    add_balance(
        user_id,
        amount
    )

    cursor.execute(
        """
        UPDATE promocodes
        SET uses_left = uses_left - 1
        WHERE code = ?
        """,
        (code,)
    )

    cursor.execute(
        """
        INSERT INTO promo_uses
        (
            user_id,
            code
        )
        VALUES (?, ?)
        """,
        (
            user_id,
            code
        )
    )

    db.commit()

    await message.answer(
        f"🎁 Промокод активирован!\n"
        f"💰 Получено: "
        f"<b>{format_money(amount)} €</b>"
    )


# ============================================================
# /админ
# ============================================================

@dp.message(F.text == "/админ")
async def admin_handler(message: Message):

    if not is_admin(message.from_user.id):
        return

    await message.answer(
        """
🔧 <b>АДМИН КОМАНДЫ</b>
"""
    )


# ============================================================
# КУБЫ
# ============================================================

@dp.message(F.text.lower().startswith("кубы"))
async def dice_handler(message: Message):

    if not await check_access(message):
        return

    parts = message.text.split()

    if len(parts) != 3:
        return

    amount = parse_amount(parts[1])

    try:
        number = int(parts[2])
    except ValueError:
        return

    if amount is None:
        return

    if number < 1 or number > 6:
        return

    user_id = message.from_user.id

    unlimited = is_unlimited(user_id)

    if not unlimited:

        balance = get_balance(user_id)

        if amount > balance:
            await message.answer(
                "❌ Недостаточно EURO."
            )
            return

        remove_balance(
            user_id,
            amount
        )

    dice_message = await message.answer_dice(
        emoji="🎲"
    )

    result = dice_message.dice.value

    user_name = get_user_name(
        message.from_user
    )

    if result == number:

        winnings = amount * 6

        add_balance(
            user_id,
            winnings
        )

        await message.answer(
            f"🎉 {user_name} угадал!\n"
            f"Выпало: <b>{result}</b>\n"
            f"💰 Выигрыш: "
            f"<b>{format_money(winnings)} €</b>"
        )

    else:

        await message.answer(
            f"💔 {user_name} не угадал.\n"
            f"Выпало: <b>{result}</b>, "
            f"ты ставил на <b>{number}</b>\n"
            f"Проебал: "
            f"<b>{format_money(amount)} €</b>"
        )


# ============================================================
# ДЖОКЕР
# ============================================================

@dp.message(F.text.lower().startswith("джокер"))
async def joker_handler(message: Message):

    if not await check_access(message):
        return

    parts = message.text.split()

    if len(parts) != 2:
        return

    amount = parse_amount(parts[1])

    if amount is None:
        return

    user_id = message.from_user.id

    if user_id in joker_games:
        return

    unlimited = is_unlimited(user_id)

    if not unlimited:

        balance = get_balance(user_id)

        if amount > balance:
            await message.answer(
                "❌ Недостаточно EURO."
            )
            return

        remove_balance(
            user_id,
            amount
        )

    joker_games[user_id] = {
        "bet": amount,
        "level": 0,
        "buttons": [
            "❓",
            "❓",
            "❓"
        ]
    }

    user_name = get_user_name(
        message.from_user
    )

    await message.answer(
        f"{user_name}, начал игру джокер!\n"
        f"💰Ставка: "
        f"{format_money(amount)} €\n\n"
        f"❓❓❓",
        reply_markup=get_joker_keyboard(user_id)
    )


# ============================================================
# МНОЖИТЕЛЬ ДЖОКЕРА
# ============================================================

def get_joker_multiplier(level):

    if level <= 4:

        return 1.0 + level * 0.25

    if level <= 7:

        return 2.0 + (level - 4)

    return 5.0 + (level - 7) * 1.5


# ============================================================
# КЛАВИАТУРА ДЖОКЕРА
# ============================================================

def get_joker_keyboard(user_id):

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❓",
                    callback_data=f"joker:{user_id}:0"
                ),
                InlineKeyboardButton(
                    text="❓",
                    callback_data=f"joker:{user_id}:1"
                ),
                InlineKeyboardButton(
                    text="❓",
                    callback_data=f"joker:{user_id}:2"
                )
            ],
            [
                InlineKeyboardButton(
                    text="💰 Забрать",
                    callback_data=f"joker_take:{user_id}"
                )
            ]
        ]
    )


# ============================================================
# КНОПКИ ДЖОКЕРА
# ============================================================

@dp.callback_query(F.data.startswith("joker:"))
async def joker_button_handler(
    callback: CallbackQuery
):

    parts = callback.data.split(":")

    if len(parts) != 3:
        await callback.answer()
        return

    try:

        owner_id = int(parts[1])
        button_id = int(parts[2])

    except ValueError:

        await callback.answer()
        return

    user_id = callback.from_user.id

    if user_id != owner_id:

        await callback.answer(
            "❌ Это не твоя игра!",
            show_alert=True
        )

        return

    if user_id not in joker_games:

        await callback.answer(
            "❌ Игра уже закончена.",
            show_alert=True
        )

        return

    game = joker_games[user_id]

    if game["buttons"][button_id] != "❓":

        await callback.answer(
            "❗ Эта кнопка уже открыта!",
            show_alert=True
        )

        return

    result = random.choices(
        ["win", "lose"],
        weights=[2, 1],
        k=1
    )[0]

    if result == "lose":

        game["buttons"][button_id] = "💀"

        result_buttons = "".join(
            game["buttons"]
        )

        del joker_games[user_id]

        await callback.message.edit_text(
            f"{result_buttons}"
        )

        await callback.answer(
            "💀"
        )

        return

    game["buttons"][button_id] = "🃏"

    game["level"] += 1

    multiplier = get_joker_multiplier(
        game["level"]
    )

    result_buttons = "".join(
        game["buttons"]
    )

    if all(
        button != "❓"
        for button in game["buttons"]
    ):

        game["buttons"] = [
            "❓",
            "❓",
            "❓"
        ]

        result_buttons += "\n❓❓❓"

    await callback.message.edit_text(
        f"{result_buttons}",
        reply_markup=get_joker_keyboard(
            user_id
        )
    )

    await callback.answer(
        f"🃏 {multiplier:g}x"
    )


# ============================================================
# ЗАБРАТЬ ДЖОКЕР
# ============================================================

@dp.callback_query(F.data.startswith("joker_take:"))
async def joker_take_handler(
    callback: CallbackQuery
):

    try:

        owner_id = int(
            callback.data.split(":")[1]
        )

    except (ValueError, IndexError):

        await callback.answer()
        return

    user_id = callback.from_user.id

    if user_id != owner_id:

        await callback.answer(
            "❌ Это не твоя игра!",
            show_alert=True
        )

        return

    if user_id not in joker_games:

        await callback.answer(
            "❌ Игра уже закончена.",
            show_alert=True
        )

        return

    game = joker_games[user_id]

    bet = game["bet"]

    multiplier = get_joker_multiplier(
        game["level"]
    )

    winnings = bet * multiplier

    add_balance(
        user_id,
        winnings
    )

    del joker_games[user_id]

    await callback.message.edit_text(
        f"💰 Получено: "
        f"<b>{format_money(winnings)} €</b>"
    )

    await callback.answer(
        "💰"
    )


# ============================================================
# РУЛЕТКА — СТАВКА
# ============================================================

@dp.message(
    F.text.regexp(
        r"^\s*\d+(?:[.,]\d+)?\s+[кчКЧ]\s*$"
    )
)
async def roulette_bet_handler(message: Message):

    if not await check_access(message):
        return

    parts = message.text.split()

    amount = parse_amount(
        parts[0]
    )

    if amount is None:
        return

    color = (
        "RED"
        if parts[1].lower() == "к"
        else "BLACK"
    )

    user_id = message.from_user.id

    cursor.execute(
        """
        SELECT user_id
        FROM roulette_bets
        WHERE user_id = ?
        """,
        (user_id,)
    )

    if cursor.fetchone() is not None:
        return

    unlimited = is_unlimited(user_id)

    if not unlimited:

        balance = get_balance(user_id)

        if amount > balance:
            await message.answer(
                "❌ Недостаточно EURO."
            )
            return

        remove_balance(
            user_id,
            amount
        )

    cursor.execute(
        """
        INSERT INTO roulette_bets
        (
            user_id,
            amount,
            color
        )
        VALUES (?, ?, ?)
        """,
        (
            user_id,
            amount,
            color
        )
    )

    db.commit()

    await message.answer(
        f"Ставка принята: "
        f"{format_money(amount)} € "
        f"на {color}"
    )


# ============================================================
# РУЛЕТКА — ГО
# ============================================================

@dp.message(F.text.lower() == "го")
async def roulette_go_handler(message: Message):

    if not await check_access(message):
        return

    user_id = message.from_user.id

    cursor.execute(
        """
        SELECT amount, color
        FROM roulette_bets
        WHERE user_id = ?
        """,
        (user_id,)
    )

    bet = cursor.fetchone()

    if bet is None:
        return

    amount = float(
        bet["amount"]
    )

    selected_color = bet["color"]

    result_color = random.choice(
        [
            "RED",
            "BLACK"
        ]
    )

    result_emoji = (
        "🔴"
        if result_color == "RED"
        else "⚫️"
    )

    user_name = get_user_name(
        message.from_user
    )

    if result_color == selected_color:

        winnings = amount * 2

        add_balance(
            user_id,
            winnings
        )

        await message.answer(
            f"💕Выйгрыш, выпало "
            f"{result_emoji}\n\n"
            f"{user_name} "
            f"{format_money(winnings)} € "
            f"на {selected_color}"
        )

    else:

        await message.answer(
            f"💔Проигрыш, выпало: "
            f"{result_emoji}\n\n"
            f"{user_name} "
            f"{format_money(amount)} € "
            f"на {selected_color}"
        )

    cursor.execute(
        """
        DELETE FROM roulette_bets
        WHERE user_id = ?
        """,
        (user_id,)
    )

    db.commit()


# ============================================================
# ЗАПУСК
# ============================================================

async def main():

    print("EURO запущен!")

    await dp.start_polling(
        bot
    )


if __name__ == "__main__":

    try:

        asyncio.run(
            main()
        )

    except KeyboardInterrupt:

        print("EURO остановлен.")

    finally:

        db.close()