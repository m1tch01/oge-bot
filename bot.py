import os
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, LabeledPrice, PreCheckoutQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import CommandStart, Command

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0").strip())

STARS_PRICE = 269
PRODUCT_TITLE = "VIP-доступ: Сборники задач ОГЭ"
SUPPORT_USERNAME = "suport_otv_isoge"  # <-- ВПИШИ СЮДА АНГЛИЙСКИЙ ЮЗЕРНЕЙМ ПОДДЕРЖКИ

# Автоматически собираем правильную ссылку со слэшем /
CLEAN_SUPPORT = SUPPORT_USERNAME.strip().rstrip("/").split("/")[-1].lstrip("@")
SUPPORT_URL = "/".join(["https://t.me", CLEAN_SUPPORT])

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

async def create_vip_link() -> str:
    invite = await bot.create_chat_invite_link(chat_id=CHANNEL_ID, member_limit=1)
    return invite.invite_link

@dp.message(CommandStart())
async def cmd_start(message: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⭐ Получить доступ ({STARS_PRICE} ⭐)", callback_data="pay_stars")],
        [InlineKeyboardButton(text="💬 Написать в поддержку", url=SUPPORT_URL)]
    ])
    await message.answer(
        "👋 **Привет! Добро пожаловать!**\n\n"
        "Здесь ты можешь получить доступ в наш **закрытый VIP-канал** со всеми сливами ОГЭ и УС, "
        "выжимками правил и разборами для быстрой подготовки к ОГЭ.\n\n"
        "🔒 Доступ выдается **навсегда**.\n"
        "⚡ Сразу после оплаты бот пришлет твою личную одноразовую ссылку на вход.",
        reply_markup=kb,
        parse_mode="Markdown"
    )

@dp.message(Command("support"))
async def cmd_support(message: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Открыть чат с поддержкой", url=SUPPORT_URL)]
    ])
    await message.answer("Если возникли вопросы по оплате или материалам, напиши нам:", reply_markup=kb)

@dp.callback_query(F.data == "pay_stars")
async def send_stars_invoice(call: CallbackQuery):
    await call.message.answer_invoice(
        title=PRODUCT_TITLE,
        description="Личная одноразовая ссылка на вход в закрытый VIP-канал со сборниками ОГЭ.",
        payload="vip_access_stars",
        currency="XTR",
        prices=[LabeledPrice(label="Доступ в VIP-канал", amount=STARS_PRICE)]
    )
    await call.answer()

@dp.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@dp.message(F.successful_payment)
async def success_stars_payment(message: Message):
    try:
        link = await create_vip_link()
        await message.answer(
            "✅ **Оплата прошла успешно!**\n\n"
            f"Вот твоя личная одноразовая ссылка в VIP-канал (никому не пересылай, пустит только 1 человека):\n{link}",
            parse_mode="Markdown"
        )
    except Exception:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💬 Написать в поддержку", url=SUPPORT_URL)]
        ])
        await message.answer(
            "✅ **Оплата прошла!** Но возникла заминка с выдачей ссылки — нажми кнопку ниже и напиши нам, сразу добавим вручную.",
            reply_markup=kb,
            parse_mode="Markdown"
        )

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
