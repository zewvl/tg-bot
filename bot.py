import os
import logging
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import Message, BusinessMessagesDeleted
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
WEBHOOK_HOST = os.getenv("RENDER_EXTERNAL_URL")
WEBHOOK_PATH = f"/webhook/{BOT_TOKEN}"
WEBHOOK_URL = f"{WEBHOOK_HOST}{WEBHOOK_PATH}"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

messages_cache = {}

@dp.business_message()
async def cache_business_message(message: Message):
    key = (message.chat.id, message.message_id)
    sender = message.from_user.full_name if message.from_user else "Неизвестно"
    messages_cache[key] = {
        "sender": sender,
        "text": message.text or message.caption or "",
        "photo": message.photo[-1].file_id if message.photo else None,
        "voice": message.voice.file_id if message.voice else None,
        "video_note": message.video_note.file_id if message.video_note else None,
        "video": message.video.file_id if message.video else None,
    }

@dp.edited_business_message()
async def on_edited_message(message: Message):
    key = (message.chat.id, message.message_id)
    old_data = messages_cache.get(key)
    new_text = message.text or message.caption or "[медиа без текста]"
    sender = message.from_user.full_name if message.from_user else "Неизвестно"

    if old_data:
        old_text = old_data["text"] or "[медиа без текста]"
        old_data["text"] = new_text
        report = (
            f"✏️ **Сообщение изменено**\n"
            f"👤 От: {sender}\n"
            f"❌ **Было:** {old_text}\n"
            f"✅ **Стало:** {new_text}"
        )
    else:
        report = (
            f"✏️ **Сообщение изменено**\n"
            f"👤 От: {sender}\n"
            f"✅ **Стало:** {new_text}"
        )
    await bot.send_message(ADMIN_ID, report, parse_mode="Markdown")

@dp.deleted_business_messages()
async def on_deleted_messages(event: BusinessMessagesDeleted):
    chat_id = event.chat.id
    for msg_id in event.message_ids:
        key = (chat_id, msg_id)
        saved = messages_cache.pop(key, None)
        if not saved:
            await bot.send_message(
                ADMIN_ID,
                f"🗑 Удалено сообщение (ID: {msg_id}), но оно было отправлено до запуска бота."
            )
            continue

        header = f"🗑 **Удалено сообщение**\n👤 От: {saved['sender']}\n"
        if saved["text"]:
            header += f"💬 Текст: {saved['text']}"

        if saved["photo"]:
            await bot.send_photo(ADMIN_ID, saved["photo"], caption=header, parse_mode="Markdown")
        elif saved["voice"]:
            await bot.send_message(ADMIN_ID, header, parse_mode="Markdown")
            await bot.send_voice(ADMIN_ID, saved["voice"])
        elif saved["video_note"]:
            await bot.send_message(ADMIN_ID, header, parse_mode="Markdown")
            await bot.send_video_note(ADMIN_ID, saved["video_note"])
        elif saved["video"]:
            await bot.send_video(ADMIN_ID, saved["video"], caption=header, parse_mode="Markdown")
        else:
            await bot.send_message(ADMIN_ID, header, parse_mode="Markdown")

async def on_startup(bot: Bot):
    await bot.set_webhook(WEBHOOK_URL)

async def health_check(request):
    return web.Response(text="Bot is alive!")

def main():
    dp.startup.register(on_startup)
    app = web.Application()
    app.router.add_get("/", health_check)
    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)
    port = int(os.getenv("PORT", 10000))
    web.run_app(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
