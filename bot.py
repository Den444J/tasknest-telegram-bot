import asyncio
import os
import logging
import aiosqlite
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.filters import CommandStart, Command

# ------------------- CONFIG -------------------

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_NAME = "tasks.db"

logging.basicConfig(level=logging.INFO)

# ------------------- DATABASE -------------------

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                text TEXT,
                is_done INTEGER DEFAULT 0
            )
        """)
        await db.commit()


async def add_task(user_id: int, text: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO tasks (user_id, text) VALUES (?, ?)",
            (user_id, text),
        )
        await db.commit()


async def get_tasks(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT id, text, is_done FROM tasks WHERE user_id = ?",
            (user_id,),
        )
        return await cursor.fetchall()


async def toggle_task(task_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            UPDATE tasks
            SET is_done = NOT is_done
            WHERE id = ?
        """, (task_id,))
        await db.commit()


async def delete_task(task_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,),
        )
        await db.commit()


# ------------------- KEYBOARD -------------------

def task_keyboard(task_id: int, is_done: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅" if not is_done else "↩️",
                    callback_data=f"toggle:{task_id}",
                ),
                InlineKeyboardButton(
                    text="🗑",
                    callback_data=f"delete:{task_id}",
                ),
            ]
        ]
    )


# ------------------- BOT -------------------

async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # --- START ---
    @dp.message(CommandStart())
    async def start_handler(message: Message):
        await message.answer(
            "👋 Привет!\n\n"
            "Я To-Do бот.\n\n"
            "Команды:\n"
            "/add <текст> — добавить задачу\n"
            "/tasks — показать задачи"
        )

    # --- ADD ---
    @dp.message(Command("add"))
    async def add_handler(message: Message):
        text = message.text.replace("/add ", "")

        if not text:
            await message.answer("❗ Введите текст задачи.")
            return

        await add_task(message.from_user.id, text)
        await message.answer("✅ Задача добавлена!")

    # --- LIST ---
    @dp.message(Command("tasks"))
    async def tasks_handler(message: Message):
        tasks = await get_tasks(message.from_user.id)

        if not tasks:
            await message.answer("📭 У вас нет задач.")
            return

        for task_id, text, is_done in tasks:
            status = "✅" if is_done else "⬜"
            await message.answer(
                f"{status} {text}",
                reply_markup=task_keyboard(task_id, is_done),
            )

    # --- TOGGLE ---
    @dp.callback_query(F.data.startswith("toggle:"))
    async def toggle_handler(callback: CallbackQuery):
        task_id = int(callback.data.split(":")[1])
        await toggle_task(task_id)
        await callback.answer("Статус обновлён")
        await callback.message.edit_reply_markup()

    # --- DELETE ---
    @dp.callback_query(F.data.startswith("delete:"))
    async def delete_handler(callback: CallbackQuery):
        task_id = int(callback.data.split(":")[1])
        await delete_task(task_id)
        await callback.message.delete()
        await callback.answer("Удалено")

    # init DB and start
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
