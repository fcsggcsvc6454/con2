import asyncio
import logging
import re
import os
import sqlite3
import pandas as pd
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

# Muhit o'zgaruvchilari
BOT_TOKEN = os.getenv("8711832651:AAEfOIUK3-BxVECxuh7yIZJzViKhk1SGOQY")
ADMIN_ID = int(os.getenv(6962379793))

# Railway uchun doimiy xotira (Volume)
DATA_DIR = "/app/data"
os.makedirs(DATA_DIR, exist_ok=True)
EXCEL_FILE = os.path.join(DATA_DIR, "baza.xlsx")
DB_FILE = os.path.join(DATA_DIR, "users.db")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# SQLite bazasini sozlash
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Foydalanuvchilar profili
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY,
                        first_name TEXT,
                        last_name TEXT
                    )''')
    # Foydalanuvchilar tekshirgan raqamlar tarixi
    cursor.execute('''CREATE TABLE IF NOT EXISTS checked_numbers (
                        user_id INTEGER,
                        phone_number TEXT,
                        check_date DATE,
                        FOREIGN KEY(user_id) REFERENCES users(user_id)
                    )''')
    conn.commit()
    conn.close()

init_db()

# Ro'yxatdan o'tish holatlari
class Registration(StatesGroup):
    first_name = State()
    last_name = State()

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT first_name FROM users WHERE user_id=?", (message.from_user.id,))
    user = cursor.fetchone()
    conn.close()

    if user:
        await message.answer(f"Qaytganingizdan xursandmiz, {user[0]}! \nTekshirish uchun raqamlarni yuboring.")
    else:
        await message.answer("Assalomu alaykum! Profil yaratish uchun, iltimos, ismingizni kiriting:")
        await state.set_state(Registration.first_name)

# Ismni qabul qilish
@dp.message(Registration.first_name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(first_name=message.text)
    await message.answer("Endi familiyangizni kiriting:")
    await state.set_state(Registration.last_name)

# Familiyani qabul qilish va profilni saqlash
@dp.message(Registration.last_name)
async def process_surname(message: Message, state: FSMContext):
    data = await state.get_data()
    first_name = data['first_name']
    last_name = message.text

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO users (user_id, first_name, last_name) VALUES (?, ?, ?)",
                   (message.from_user.id, first_name, last_name))
    conn.commit()
    conn.close()

    await state.clear()
    await message.answer(f"✅ Profil muvaffaqiyatli yaratildi, {first_name}!\n\nEndi tekshirish uchun 100 tagacha raqam yuborishingiz mumkin.")

# Admin Excel yuklashi
@dp.message(F.document, F.from_user.id == ADMIN_ID)
async def handle_document(message: Message):
    if message.document.file_name.endswith('.xlsx'):
        msg = await message.answer("📥 Excel fayl qabul qilinmoqda...")
        try:
            file_id = message.document.file_id
            file = await bot.get_file(file_id)
            await bot.download_file(file.file_path, EXCEL_FILE)
            await msg.edit_text("✅ Asosiy Excel baza yangilandi!")
        except Exception as e:
            await msg.edit_text(f"❌ Fayl yuklashda xatolik: {e}")
    else:
        await message.answer("❌ Faqat .xlsx fayl yuboring.")

# Raqamlarni tekshirish (Faqat ro'yxatdan o'tganlar uchun)
@dp.message(F.text)
async def check_numbers(message: Message, state: FSMContext):
    if await state.get_state() is not None:
        return # Agar ro'yxatdan o'tayotgan bo'lsa, kod pastga o'tmaydi

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id=?", (message.from_user.id,))
    if not cursor.fetchone():
        conn.close()
        return await message.answer("Iltimos, avval /start ni bosib profil yarating.")

    if not os.path.exists(EXCEL_FILE):
        conn.close()
        return await message.answer("⚠️ Asosiy Excel baza yuklanmagan. Admin kutmoqdamiz.")

    input_numbers = re.findall(r'\d{7,15}', message.text)
    if not input_numbers:
        conn.close()
        return await message.answer("❌ Xabaringizda raqamlar topilmadi.")
    if len(input_numbers) > 100:
        conn.close()
        return await message.answer("⚠️ Birdaniga ko'pi bilan 100 ta raqam kiriting.")

    msg = await message.answer("🔍 Baza va tarixingiz tekshirilmoqda...")

    try:
        df = pd.read_excel(EXCEL_FILE)
        df['Raqam'] = df['Raqam'].astype(str)
        df['Sana'] = pd.to_datetime(df['Sana'])
        bugun = datetime.now().date()
        
        natijalar = {"bugun": 0, "avval": 0, "topilmadi": 0, "takror_uzida": 0}
        takroriy_raqamlar = []

        # Foydalanuvchining avvalgi tekshirgan raqamlarini bazadan olish
        cursor.execute("SELECT phone_number FROM checked_numbers WHERE user_id=?", (message.from_user.id,))
        user_history = set([row[0] for row in cursor.fetchall()])

        for raqam in input_numbers:
            # 1. O'zining tarixidan tekshirish
            if raqam in user_history:
                natijalar["takror_uzida"] += 1
                takroriy_raqamlar.append(raqam)
                continue # Agar o'zi avval kiritgan bo'lsa, asosiy bazadan qidirmay keyingisiga o'tadi
            
            # 2. Asosiy Excel bazadan tekshirish
            match = df[df['Raqam'].str.contains(raqam, na=False)]
            if not match.empty:
                sana_db = match.iloc[0]['Sana'].date()
                if sana_db == bugun:
                    natijalar["bugun"] += 1
                else:
                    natijalar["avval"] += 1
            else:
                natijalar["topilmadi"] += 1
                
            # 3. Yangi raqamni tarixiga saqlab qo'yish
            cursor.execute("INSERT INTO checked_numbers (user_id, phone_number, check_date) VALUES (?, ?, ?)",
                           (message.from_user.id, raqam, bugun))

        conn.commit()
        conn.close()

        javob = (
            f"✅ **Tekshiruv yakunlandi!**\n\n"
            f"📊 Kiritildi: {len(input_numbers)} ta\n"
            f"📅 Bugun bazada bor: {natijalar['bugun']} ta\n"
            f"🗓 Avvalgi kunlarda bazada bor: {natijalar['avval']} ta\n"
            f"❌ Bazadan topilmagan: {natijalar['topilmadi']} ta\n"
            f"⚠️ **Siz avval tekshirgan raqamlar**: {natijalar['takror_uzida']} ta"
        )
        
        if natijalar['takror_uzida'] > 0:
            javob += f"\n\n*(Avval kiritganlaringiz: {', '.join(takroriy_raqamlar[:5])} ...)*"

        await msg.edit_text(javob, parse_mode="Markdown")
        
    except Exception as e:
        conn.close()
        await msg.edit_text(f"⚠️ Xatolik yuz berdi: {e}")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
