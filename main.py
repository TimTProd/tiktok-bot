import asyncio
import os
import re
import json
from datetime import date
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

# Файл для хранения статистики отправок
STATS_FILE = "daily_stats.json"
DAILY_LIMIT = 2

# Функции для работы с лимитом
def load_stats() -> dict:
    """Загружает статистику из файла"""
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_stats(stats: dict):
    """Сохраняет статистику в файл"""
    with open(STATS_FILE, 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

def get_today_count(user_id: int) -> int:
    """Возвращает количество отправленных тиктоков сегодня для конкретного пользователя"""
    stats = load_stats()
    today = str(date.today())
    if today not in stats:
        return 0
    return stats[today].get(str(user_id), 0)

def increment_today_count(user_id: int):
    """Увеличивает счетчик отправленных тиктоков на сегодня для конкретного пользователя"""
    stats = load_stats()
    today = str(date.today())
    if today not in stats:
        stats[today] = {}
    if str(user_id) not in stats[today]:
        stats[today][str(user_id)] = 0
    stats[today][str(user_id)] += 1
    save_stats(stats)

def can_send_tiktok(user_id: int) -> bool:
    """Проверяет, можно ли отправить тикток (не превышен лимит) для конкретного пользователя"""
    return get_today_count(user_id) < DAILY_LIMIT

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
        "я скачаю его и перешлю."
    )

# Обработчик ссылок
@dp.message(F.text)
async def handle_message(message: types.Message):
    text = message.text.strip()
    
    # Проверяем, является ли текст ссылкой на TikTok
    if not is_tiktok_url(text):
        await message.answer("Че?")
        return
    
    # Получаем ID пользователя
    user_id = message.from_user.id
    
    # Проверяем лимит на количество тиктоков в день для этого пользователя
    if not can_send_tiktok(user_id):
        today_count = get_today_count(user_id)
        await message.answer(
            f"Ты че совсем рамки перепутал?? Сегодня уже отправлено {today_count} из {DAILY_LIMIT} тиктоков. "
            f"На завтра оставь."
        )
        return
    
    # Отправляем сообщение о начале процесса
    await message.answer("Пересылаю...")
    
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
        
        # Увеличиваем счетчик отправленных тиктоков для этого пользователя
        increment_today_count(user_id)
        
        # Удаляем файл после отправки
        os.remove(video_path)
        
        # Отвечаем отправителю
        today_count = get_today_count(user_id)
        remaining = DAILY_LIMIT - today_count
        await message.answer(
            f"Переслано! Осталось тиктоков на сегодня: {remaining}"
        )
        
    except Exception as e:
        print(f"Ошибка: {e}")
        await message.answer("Че?")

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
