import asyncio
import os
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import FSInputFile
from dotenv import load_dotenv
import yt_dlp

# Загружаем переменные окружения из .env
load_dotenv()

# Получаем настройки из переменных окружения
BOT_TOKEN = os.getenv("BOT_TOKEN")
TARGET_USER_ID = int(os.getenv("TARGET_USER_ID"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Проверка, является ли ссылка TikTok
def is_tiktok_url(url: str) -> bool:
    tiktok_patterns = [
        r'https?://(?:www\.)?tiktok\.com/@[\w\.-]+/video/\d+',
        r'https?://(?:vm|vt)\.tiktok\.com/[\w\.-]+',
        r'https?://(?:www\.)?tiktok\.com/t/[\w\.-]+'
    ]
    return any(re.match(pattern, url) for pattern in tiktok_patterns)

# Скачивание видео с TikTok
async def download_tiktok_video(url: str) -> str:
    ydl_opts = {
        'format': 'best',
        'outtmpl': 'downloads/%(id)s.%(ext)s',
        'quiet': True,
        'no_warnings': True,
    }
    
    # Создаем папку для загрузок
    os.makedirs('downloads', exist_ok=True)
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return filename

# Обработчик команды /start
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! Отправь мне ссылку на TikTok видео, "
        "и я перешлю его нужному пользователю."
    )

# Обработчик ссылок
@dp.message(F.text)
async def handle_message(message: types.Message):
    text = message.text.strip()
    
    # Проверяем, является ли текст ссылкой на TikTok
    if not is_tiktok_url(text):
        await message.answer("Че?")
        return
    
    try:
        # Скачиваем видео
        video_path = await download_tiktok_video(text)
        
        # Формируем информацию об отправителе
        sender_name = message.from_user.full_name
        sender_username = f"@{message.from_user.username}" if message.from_user.username else "без username"
        caption = f"От: {sender_name} ({sender_username})"
        
        # Отправляем видео целевому пользователю
        video_file = FSInputFile(video_path)
        await bot.send_video(
            chat_id=TARGET_USER_ID,
            video=video_file,
            caption=caption
        )
        
        # Удаляем файл после отправки
        os.remove(video_path)
        
        # Отвечаем отправителю
        await message.answer("Переслано!")
        
    except Exception as e:
        print(f"Ошибка: {e}")
        await message.answer("Че?")

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
