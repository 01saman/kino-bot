import sqlite3
import logging
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.utils import executor
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

# --- 1. SOZLAMALAR ---
API_TOKEN = '8591838367:AAFms-M4TLBrnQ71yQjXS3c5U0IRM2PfSFE'
ADMIN_ID = 5933901602 

CHANNELS_DATA = [
    {"link": "https://t.me/+n0lTJoahFBpiZmRi", "id": "-1003450721049", "name": "🎬 1-Kanal "}, 
    {"link": "https://t.me/+2wzZghW0lnI3NjQy", "id": "-1003505998543", "name": "🎬 2-Kanal "},
    {"link": "https://t.me/+zi0qOvK_gfM4ZTUy", "id": "-1003503491364", "name": "🎬 3-Kanal "},
    {"link": "https://t.me/+ge8og92_QJQ4YzAy", "id": "-1003692469173", "name": "🎬 4-Kanal "},
    {"link": "https://t.me/+3y9tTJDI4pdjNGYy", "id": "-1003637307965", "name": "🎬 5-Kanal "},
]

# --- 2. BAZA ---
conn = sqlite3.connect('kinolar.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS movies (code TEXT PRIMARY KEY, file_id TEXT, caption TEXT)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, request_count INTEGER DEFAULT 0)''')
conn.commit()

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)
logging.basicConfig(level=logging.INFO)

auto_mode = {}      
reklama_mode = {}   
user_last_code = {} 

# --- 3. ADMIN TUGMALARI ---
def get_admin_keyboard():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(KeyboardButton("📊 Statistika"), KeyboardButton("🎬 Kino Qo'shish"))
    keyboard.add(KeyboardButton("📢 Reklama"), KeyboardButton("📜 Kinolar Ro'yxati"))
    keyboard.add(KeyboardButton("🛑 Rejimni To'xtatish"))
    return keyboard

# --- 4. MAJBURIY OBUNA (SO'ROV SANASH) ---
@dp.chat_join_request_handler()
async def track_join_request(chat_join_request: types.ChatJoinRequest):
    user_id = chat_join_request.from_user.id
    cursor.execute("INSERT OR IGNORE INTO users (user_id, request_count) VALUES (?, 0)", (user_id,))
    cursor.execute("UPDATE users SET request_count = request_count + 1 WHERE user_id = ?", (user_id,))
    conn.commit()

async def check_subscription(user_id):
    cursor.execute("SELECT request_count FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    if res and res[0] >= len(CHANNELS_DATA):
        return True
    return False

def get_sub_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=1)
    for ch in CHANNELS_DATA:
        keyboard.add(InlineKeyboardButton(text=ch['name'], url=ch['link']))
    keyboard.add(InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="check_subs"))
    return keyboard

# --- 5. ADMIN PANEL ISHLASHI ---

@dp.message_handler(commands=['admin'], user_id=ADMIN_ID)
async def admin_panel(message: types.Message):
    await message.answer("Xush kelibsiz Admin! Kerakli bo'limni tanlang:", reply_markup=get_admin_keyboard())

@dp.message_handler(lambda m: m.text == "📊 Statistika", user_id=ADMIN_ID)
async def admin_stat(message: types.Message):
    cursor.execute("SELECT COUNT(*) FROM users")
    u_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM movies")
    m_count = cursor.fetchone()[0]
    await message.answer(f"📊 **Bot Statistikasi:**\n\n👤 Foydalanuvchilar: {u_count} ta\n🎬 Kinolar: {m_count} ta")

@dp.message_handler(lambda m: m.text == "🎬 Kino Qo'shish", user_id=ADMIN_ID)
async def admin_add(message: types.Message):
    auto_mode[message.from_user.id] = True
    await message.answer("🚀 Ommaviy yuklash yoqildi. Videolarni yuboring.")

@dp.message_handler(lambda m: m.text == "📢 Reklama", user_id=ADMIN_ID)
async def admin_reklama(message: types.Message):
    reklama_mode[message.from_user.id] = True
    await message.answer("📢 Reklama xabarini (rasm, video yoki matn) yuboring:")

@dp.message_handler(lambda m: m.text == "📜 Kinolar Ro'yxati", user_id=ADMIN_ID)
async def admin_list(message: types.Message):
    cursor.execute("SELECT code, caption FROM movies ORDER BY code DESC LIMIT 20")
    res = cursor.fetchall()
    text = "📜 **Oxirgi qo'shilgan 20 ta kino:**\n\n"
    for r in res:
        text += f"🔹 {r[0]} - {r[1]}\n"
    await message.answer(text if res else "Bazada kino yo'q.")

@dp.message_handler(lambda m: m.text == "🛑 Rejimni To'xtatish", user_id=ADMIN_ID)
async def admin_stop(message: types.Message):
    auto_mode[message.from_user.id] = False
    reklama_mode[message.from_user.id] = False
    await message.answer("🛑 Barcha rejimlar o'chirildi.", reply_markup=get_admin_keyboard())

# --- 6. ASOSIY HANDLING (REKLAMA VA KINO YUKLASH) ---

@dp.message_handler(content_types=['text', 'photo', 'video', 'animation'])
async def main_handler(message: types.Message):
    # Admin Reklama tarqatishi
    if message.from_user.id == ADMIN_ID and reklama_mode.get(message.from_user.id):
        cursor.execute("SELECT user_id FROM users")
        users = cursor.fetchall()
        count = 0
        for user in users:
            try:
                await bot.copy_message(chat_id=user[0], from_chat_id=message.chat.id, message_id=message.message_id)
                count += 1
                await asyncio.sleep(0.05)
            except: pass
        reklama_mode[message.from_user.id] = False
        await message.answer(f"✅ Reklama {count} kishiga yuborildi.")
        return

    # Admin Kino qo'shishi
    if message.from_user.id == ADMIN_ID and auto_mode.get(message.from_user.id) and message.video:
        cursor.execute("SELECT MAX(CAST(code AS INTEGER)) FROM movies")
        row = cursor.fetchone()
        new_code = (row[0] if row and row[0] else 1000) + 1
        cursor.execute("INSERT INTO movies VALUES (?, ?, ?)", (str(new_code), message.video.file_id, message.caption or f"Kino {new_code}"))
        conn.commit()
        await message.answer(f"✅ Saqlandi: {new_code}")
        return

    # Foydalanuvchi qidiruvi
    if message.text:
        if message.text.startswith('/'):
            if message.text == '/start':
                cursor.execute("INSERT OR IGNORE INTO users (user_id, request_count) VALUES (?, 0)", (message.from_user.id,))
                conn.commit()
                await message.answer("Salom! Kino kodini kiriting:")
            return
        
        user_last_code[message.from_user.id] = message.text
        if await check_subscription(message.from_user.id):
            cursor.execute("SELECT file_id, caption FROM movies WHERE code=?", (message.text,))
            res = cursor.fetchone()
            if res: await bot.send_video(message.chat.id, res[0], caption=res[1])
            else: await message.answer("❌ Kino topilmadi.")
        else:
            await message.answer("🎬 Avval 5 ta kanalga so'rov yuboring:", reply_markup=get_sub_keyboard())

@dp.callback_query_handler(text="check_subs")
async def check_callback(call: types.CallbackQuery):
    if await check_subscription(call.from_user.id):
        await call.message.delete()
        code = user_last_code.get(call.from_user.id)
        if code:
            cursor.execute("SELECT file_id, caption FROM movies WHERE code=?", (code,))
            res = cursor.fetchone()
            if res: await bot.send_video(call.message.chat.id, res[0], caption=res[1])
            else: await call.message.answer("✅ Tasdiqlandi! Kod yuboring.")
        else: await call.message.answer("✅ Tasdiqlandi! Kod yuboring.")
    else: await call.answer("❌ Siz hali barcha kanallarga so'rov yubormagansiz!", show_alert=True)

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)