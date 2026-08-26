import asyncio
import logging
import re
import os
import pandas as pd
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message

BOT_TOKEN = "8711832651:AAEfOIUK3-BxVECxuh7yIZJzViKhk1SGOQY"
ADMIN_ID = 6962379793
EXCEL_FILE = "baza.xlsx"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Assalomu alaykum! Ovoz bergan raqamlarni tekshirish botiga xush kelibsiz.\n\n"
        "Matn ko'rinishida raqamlarni (100 tagacha) yuboring. Men ularni baza bilan solishtirib beraman."
    )

# 1-QADAM: Admin Excel fayl yuklaganda uni qabul qilish va saqlash
@dp.message(F.document, F.from_user.id == ADMIN_ID)
async def handle_document(message: Message):
    if message.document.file_name.endswith('.xlsx'):
        msg = await message.answer("📥 Excel fayl qabul qilinmoqda...")
        try:
            file_id = message.document.file_id
            file = await bot.get_file(file_id)
            # Eski fayl o'rniga yangisini saqlaydi
            await bot.download_file(file.file_path, EXCEL_FILE)
            await msg.edit_text("✅ Baza muvaffaqiyatli yangilandi! Endi raqamlarni tekshirishingiz mumkin.")
        except Exception as e:
            await msg.edit_text(f"❌ Faylni yuklashda xatolik: {e}")
    else:
        await message.answer("❌ Iltimos, faqat .xlsx (Excel) formatidagi fayl yuboring.")

# 2-QADAM: Raqamlarni matndan ajratib olish va solishtirish
@dp.message(F.text)
async def check_numbers(message: Message):
    # Agar fayl hali yuklanmagan bo'lsa
    if not os.path.exists(EXCEL_FILE):
        return await message.answer("⚠️ Baza fayli topilmadi. Iltimos, avval Adminga murojaat qiling (Baza yuklanishi kerak).")

    # Matn ichidan 7 xonadan 15 xonagacha bo'lgan barcha sonlarni ajratib olish
    input_numbers = re.findall(r'\d{7,15}', message.text)
    
    if not input_numbers:
        return await message.answer("❌ Xabarda to'g'ri keladigan telefon raqamlari topilmadi.")
    
    if len(input_numbers) > 100:
        return await message.answer("⚠️ Iltimos, serverga og'irlik tushmasligi uchun birdaniga ko'pi bilan 100 ta raqam kiriting.")

    msg = await message.answer("🔍 Kiritilgan raqamlar baza bilan solishtirilmoqda...")

    try:
        # Excel bazani o'qish
        df = pd.read_excel(EXCEL_FILE)
        
        # Ustunlar nomini to'g'rilash va string (matn) formatiga o'tkazish
        # Excelingizda albatta "Raqam" va "Sana" degan ustun bo'lishi shart!
        df['Raqam'] = df['Raqam'].astype(str)
        df['Sana'] = pd.to_datetime(df['Sana'])
        
        bugun = datetime.now().date()
        natijalar = {"bugun": 0, "avval": 0, "topilmadi": 0}
        
        for raqam in input_numbers:
            # Kiritilgan raqam Exceldagi raqam ichida bormi tekshiramiz
            match = df[df['Raqam'].str.contains(raqam, na=False)]
            
            if not match.empty:
                sana_db = match.iloc[0]['Sana'].date()
                if sana_db == bugun:
                    natijalar["bugun"] += 1
                else:
                    natijalar["avval"] += 1
            else:
                natijalar["topilmadi"] += 1
                
        javob = (
            f"✅ **Tekshiruv yakunlandi!**\n\n"
            f"📊 Jami tekshirildi: {len(input_numbers)} ta raqam\n"
            f"📅 Bugun ovoz berganlar: {natijalar['bugun']} ta\n"
            f"🗓 Avvalgi kunlarda ovoz berganlar: {natijalar['avval']} ta\n"
            f"❌ Bazadan umuman topilmaganlar: {natijalar['topilmadi']} ta"
        )
        await msg.edit_text(javob, parse_mode="Markdown")
        
    except KeyError:
        await msg.edit_text("⚠️ Xatolik: Excel faylda 'Raqam' yoki 'Sana' nomli ustunlar topilmadi. Iltimos bazani to'g'rilab qayta yuklang.")
    except Exception as e:
        await msg.edit_text(f"⚠️ Kutilmagan xatolik yuz berdi: {e}")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
