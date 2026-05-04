import asyncio
import logging
import sqlite3
import os
import subprocess
from aiohttp import web  # Render uchun qo'shildi
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# ================= KONSENTRAT VA SOZLAMALAR =================
BOT_TOKEN = "8734482130:AAGg_kg2l2qct3wvgMYm-YaR86vCFcSdt4M"
ADMIN_ID = 8426582765  # Sizning Telegram ID raqamingiz
ADMIN_USERNAME = "@vsf911"
CHANNEL_USERNAME = "@vsf_lvl"
REFERRAL_BONUS = 5000

# Bot narxlari
PRICES = {
    "video_dl": 30000,
    "ai_image": 40000,
    "ai_video": 80000
}

# Jaryonlarni ushlab turish uchun luga (Running bots)
active_bots = {}

os.makedirs("hosted_bots", exist_ok=True)
os.makedirs("bot_logs", exist_ok=True)

bot = Bot(token=BOT_TOKEN, parse_mode="HTML")
dp = Dispatcher()

# ================= BAZA (SQLite) =================
def init_db():
    conn = sqlite3.connect("builder.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0, invited_by INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS bots
                 (bot_id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, bot_type TEXT, 
                  token TEXT, bot_admin_id INTEGER, status TEXT DEFAULT 'active')''')
    conn.commit()
    conn.close()

init_db()

def get_user(user_id):
    conn = sqlite3.connect("builder.db")
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    res = c.fetchone()
    conn.close()
    return res[0] if res else None

def add_user(user_id, invited_by=None):
    if get_user(user_id) is None:
        conn = sqlite3.connect("builder.db")
        c = conn.cursor()
        c.execute("INSERT INTO users (user_id, invited_by) VALUES (?, ?)", (user_id, invited_by))
        if invited_by:
            c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (REFERRAL_BONUS, invited_by))
            try:
                pass 
            except: pass
        conn.commit()
        conn.close()

def update_balance(user_id, amount):
    conn = sqlite3.connect("builder.db")
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, user_id))
    conn.commit()
    conn.close()

# ================= HOLATLAR (FSM) =================
class BotCreateState(StatesGroup):
    waiting_for_token = State()
    waiting_for_admin_id = State()

class AdminState(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_amount = State()

# ================= KLAVIATURALAR =================
def main_menu():
    kb = [
        [KeyboardButton(text="➕ Bot yaratish"), KeyboardButton(text="🤖 Botlarim")],
        [KeyboardButton(text="💳 Hisob to'ldirish"), KeyboardButton(text="👤 Shaxsiy kabinet")],
        [KeyboardButton(text="🔗 Referal"), KeyboardButton(text="📢 Bizning kanal")],
        [KeyboardButton(text="🆘 Yordam")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="🔙 Bekor qilish")]], resize_keyboard=True)

# ================= HANDLERLAR =================

@dp.message(CommandStart())
async def start_cmd(message: types.Message):
    user_id = message.from_user.id
    args = message.text.split()
    invited_by = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
    
    add_user(user_id, invited_by)
    
    text = (
        f"<b><i>Assalomu alaykum, {message.from_user.first_name}!</i></b>\n\n"
        f"👑 <b>Premium Bot Hosting va Yaratish</b> platformasiga xush kelibsiz!\n"
        f"Siz bu yerda o'z shaxsiy botlaringizni avtomatik yaratishingiz va uzluksiz ishlashini ta'minlashingiz mumkin."
    )
    await message.answer(text, reply_markup=main_menu())

@dp.message(F.text == "🔙 Bekor qilish")
async def cancel_action(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Amaliyot bekor qilindi.", reply_markup=main_menu())

@dp.message(F.text == "👤 Shaxsiy kabinet")
async def profile_cmd(message: types.Message):
    balance = get_user(message.from_user.id)
    text = (
        f"📋 <b>Shaxsiy Kabinet</b>\n\n"
        f"🆔 Chat ID: <code>{message.from_user.id}</code>\n"
        f"💰 Balans: <b>{balance} so'm</b>\n\n"
        f"<i>Yangi bot yaratish uchun hisobingizda yetarli mablag' bo'lishi lozim.</i>"
    )
    await message.answer(text)

@dp.message(F.text == "🔗 Referal")
async def referral_cmd(message: types.Message):
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start={message.from_user.id}"
    text = (
        f"🎁 <b>Do'stlarni taklif qiling va bonus oling!</b>\n\n"
        f"Sizning havolangiz orqali ro'yxatdan o'tgan har bir foydalanuvchi uchun <b>{REFERRAL_BONUS} so'm</b> beriladi.\n\n"
        f"Sizning referal havolangiz:\n<code>{ref_link}</code>"
    )
    await message.answer(text)

@dp.message(F.text.in_(["💳 Hisob to'ldirish", "🆘 Yordam"]))
async def contact_admin(message: types.Message):
    await message.answer(f"📞 Murojaat va hisobni to'ldirish uchun adminga yozing: {ADMIN_USERNAME}")

@dp.message(F.text == "📢 Bizning kanal")
async def our_channel(message: types.Message):
    await message.answer(f"🚀 Yangiliklar va yangilanishlar kanalimizda: {CHANNEL_USERNAME}")

# --- Bot Yaratish Bo'limi ---
@dp.message(F.text == "➕ Bot yaratish")
async def create_bot_menu(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🎬 Video Yuklovchi Bot - {PRICES['video_dl']} so'm", callback_data="buy_video_dl")],
        [InlineKeyboardButton(text=f"🎨 AI Rasm (NanoBanana) - {PRICES['ai_image']} so'm", callback_data="buy_ai_image")],
        [InlineKeyboardButton(text=f"🎥 AI Video (Veo 3.1) - {PRICES['ai_video']} so'm", callback_data="buy_ai_video")]
    ])
    await message.answer("🛠 <b>Qanday bot yaratmoqchisiz?</b>\nKerakli xizmatni tanlang:", reply_markup=kb)

@dp.callback_query(F.data.startswith("buy_"))
async def process_buy_bot(call: types.CallbackQuery, state: FSMContext):
    bot_type = call.data.replace("buy_", "")
    price = PRICES.get(bot_type, 0)
    balance = get_user(call.from_user.id)

    if balance < price:
        await call.answer("Mablag' yetarli emas!", show_alert=True)
        await call.message.answer(f"❌ Balansingizda mablag' yetarli emas. Xizmat narxi: {price} so'm.\nIltimos, hisobingizni to'ldiring: {ADMIN_USERNAME}")
        return

    await state.update_data(bot_type=bot_type, price=price)
    
    instruction = (
        "✅ <b>Qadam 1/2: Bot Tokenini yuboring.</b>\n\n"
        "1. @BotFather ga kiring.\n"
        "2. <code>/newbot</code> buyrug'ini bering va bot yarating.\n"
        "3. HTTP API Tokenni nusxalab, shu yerga yuboring."
    )
    await call.message.answer(instruction, reply_markup=cancel_kb())
    await state.set_state(BotCreateState.waiting_for_token)
    await call.answer()

@dp.message(BotCreateState.waiting_for_token)
async def process_token(message: types.Message, state: FSMContext):
    token = message.text.strip()
    if len(token) < 40 or ":" not in token:
        await message.answer("❌ Noto'g'ri token formati. Iltimos, @BotFather bergan tokenni to'g'ri yuboring.")
        return
    
    await state.update_data(token=token)
    await message.answer("✅ <b>Qadam 2/2: Bot Admin ID sini yuboring.</b>\nBu ID yangi botingizda sizni admin sifatida tanish uchun kerak. (Sizning ID: <code>{}</code>)".format(message.from_user.id))
    await state.set_state(BotCreateState.waiting_for_admin_id)

@dp.message(BotCreateState.waiting_for_admin_id)
async def process_admin_id(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ ID faqat raqamlardan iborat bo'lishi kerak.")
        return
    
    bot_admin_id = int(message.text)
    data = await state.get_data()
    user_id = message.from_user.id
    
    update_balance(user_id, -data['price'])
    
    conn = sqlite3.connect("builder.db")
    c = conn.cursor()
    c.execute("INSERT INTO bots (owner_id, bot_type, token, bot_admin_id) VALUES (?, ?, ?, ?)", 
              (user_id, data['bot_type'], data['token'], bot_admin_id))
    bot_db_id = c.lastrowid
    conn.commit()
    conn.close()

    await message.answer("⚙️ Botingiz tayyorlanmoqda va serverga yuklanmoqda...", reply_markup=main_menu())
    
    await host_bot(bot_db_id, data['bot_type'], data['token'], bot_admin_id, message)
    await state.clear()

async def host_bot(bot_db_id, bot_type, token, admin_id, message: types.Message):
    script_name = f"hosted_bots/bot_{bot_db_id}.py"
    log_name = f"bot_logs/bot_{bot_db_id}.log"
    
    if bot_type == "video_dl":
        bot_code = f"""
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart

bot = Bot(token="{token}")
dp = Dispatcher()

@dp.message(CommandStart())
async def start(message: types.Message):
    await message.answer("🎥 Video yuklovchi bot ishga tushdi! (Premium Template)")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
"""
    elif bot_type == "ai_image":
        bot_code = f"# AI Image Bot code using {token} and API"
    elif bot_type == "ai_video":
        bot_code = f"# AI Video Bot code using {token} and Vetrex API"

    with open(script_name, "w", encoding="utf-8") as f:
        f.write(bot_code)
    
    log_file = open(log_name, "w")
    proc = subprocess.Popen(["python3", script_name], stdout=log_file, stderr=log_file)
    active_bots[bot_db_id] = proc
    
    await message.answer(f"✅ Botingiz muvaffaqiyatli serverga ulandi va ishga tushirildi!\n<b>🤖 Botlarim</b> bo'limidan boshqarishingiz mumkin.")

# --- Admin Panel (Mablag' qo'shish) ---
@dp.message(Command("admin"))
async def admin_panel(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("👑 <b>Admin Panel</b>\nFoydalanuvchi ID sini kiriting (Pul qo'shish uchun):")
    await state.set_state(AdminState.waiting_for_user_id)

@dp.message(AdminState.waiting_for_user_id)
async def admin_get_user(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        return
    await state.update_data(target_user=int(message.text))
    await message.answer("Qancha mablag' qo'shmoqchisiz?")
    await state.set_state(AdminState.waiting_for_amount)

@dp.message(AdminState.waiting_for_amount)
async def admin_add_funds(message: types.Message, state: FSMContext):
    if not message.text.lstrip('-').isdigit():
        return
    data = await state.get_data()
    amount = int(message.text)
    update_balance(data['target_user'], amount)
    
    await message.answer(f"✅ {data['target_user']} ID li foydalanuvchiga {amount} so'm qo'shildi.")
    try:
        await bot.send_message(data['target_user'], f"💸 Hisobingiz {amount} so'mga to'ldirildi! Premium botlarni yaratishingiz mumkin.")
    except: pass
    await state.clear()

# ================= RENDER UCHUN DUMMY WEB SERVER =================
async def health_check(request):
    return web.Response(text="Safo Premium Bot ishlamoqda! 🚀")

async def main():
    print("Safo Premium Builder ishga tushdi...")
    
    # 1. Aiogram botni fonda ishga tushiramiz (Task sifatida)
    asyncio.create_task(dp.start_polling(bot))
    
    # 2. Render talab qiladigan Web Serverni yig'amiz
    app = web.Application()
    app.router.add_get('/', health_check)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Render avtomat beradigan PORTni ulaymiz (agar yo'q bo'lsa 10000 ishlatadi)
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    
    print(f"Web server {port}-portda ishga tushdi.")
    
    # Skript o'chib qolmasligi uchun cheksiz kuttiramiz
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
