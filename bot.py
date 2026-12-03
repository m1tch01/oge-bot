import os
import asyncio
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, LabeledPrice, PreCheckoutQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import CommandStart

BOT_TOKEN = os.getenv("BOT_TOKEN")
XROCKET_API_KEY = os.getenv("XROCKET_API_KEY")
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))

STARS_PRICE = 269
USDT_PRICE = "5"
PRODUCT_TITLE = "VIP-доступ: Сборники задач ОГЭ"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Запоминаем выданные счета, чтобы никто не получил 2 ссылки по одной оплате
issued_invoices = set()


async def create_vip_link() -> str:
    """Создает одноразовую ссылку в VIP-канал (сгорает после 1 входа)"""
    invite = await bot.create_chat_invite_link(
        chat_id=CHANNEL_ID,
        member_limit=1
    )
    return invite.invite_link


# 1. СТАРТОВОЕ СООБЩЕНИЕ
@dp.message(CommandStart())
async def cmd_start(message: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⭐ Оплатить Звездами ({STARS_PRICE} ⭐)", callback_data="pay_stars")],
        [InlineKeyboardButton(text=f"💎 Оплатить криптой ({USDT_PRICE} USDT)", callback_data="pay_crypto")]
    ])
    await message.answer(
        "👋 **Привет! Добро пожаловать!**\n\n"
        "Здесь ты можешь получить доступ в наш **закрытый VIP-канал** со всеми сливами ОГЭ и УС, "
        "выжимками правил и разборами для быстрой подготовки к ОГЭ.\n\n"
        "🔒 Доступ выдается **навсегда**.\n"
        "⚡ Сразу после оплаты бот пришлет твою личную одноразовую ссылку на вход.\n\n"
        "Выбирай удобный способ оплаты ниже:",
        reply_markup=kb,
        parse_mode="Markdown"
    )


# 2. ОПЛАТА ЗВЕЗДАМИ (TELEGRAM STARS)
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
    link = await create_vip_link()
    await message.answer(
        "✅ **Оплата Звездами прошла успешно!**\n\n"
        f"Вот твоя личная одноразовая ссылка в VIP-канал (никому не пересылай, пустит только 1 человека):\n{link}",
        parse_mode="Markdown"
    )


# 3. ОПЛАТА КРИПТОВАЛЮТОЙ (XROCKET)
@dp.callback_query(F.data == "pay_crypto")
async def create_crypto_invoice(call: CallbackQuery):
    async with aiohttp.ClientSession() as session:
        # Пробуем новый xRocket Pay API v1
        headers_v1 = {
            "Authorization": f"Bearer {XROCKET_API_KEY}",
            "Content-Type": "application/json"
        }
        payload_v1 = {
            "priceAmount": USDT_PRICE,
            "priceCurrency": "USDT",
            "numPayments": 1,
            "description": PRODUCT_TITLE
        }
        async with session.post("https://xrocket.exchange", json=payload_v1, headers=headers_v1) as resp:
            if resp.status in (200, 201):
                data = await resp.json()
                inv_id = data["id"]
                pay_url = data["links"]["telegramBotLink"]
                api_ver = "v1"
            else:
                # Если ключ от старого раздела Rocket Pay (Legacy API)
                headers_old = {"Rocket-Pay-Key": XROCKET_API_KEY}
                payload_old = {
                    "amount": float(USDT_PRICE),
                    "currency": "USDT",
                    "numPayments": 1,
                    "description": PRODUCT_TITLE,
                    "expiredIn": 3600
                }
                async with session.post("https://xrocket.tg", json=payload_old, headers=headers_old) as resp_old:
                    data_old = await resp_old.json()
                    if not data_old.get("success"):
                        await call.answer("⚠️ Ошибка создания счета xRocket. Проверь API-ключ в настройках кода!", show_alert=True)
                        return
                    inv_id = data_old["data"]["id"]
                    pay_url = data_old["data"]["link"]
                    api_ver = "old"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"💎 Оплатить {USDT_PRICE} USDT в xRocket", url=pay_url)],
        [InlineKeyboardButton(text="🔄 Я оплатил — проверить", callback_data=f"chk_{api_ver}_{inv_id}")]
    ])
    await call.message.answer(
        f"💎 **Счет на {USDT_PRICE} USDT создан!**\n\n"
        "1. Нажми кнопку ниже и оплати счет внутри xRocket.\n"
        "2. Вернись сюда и нажми **«Я оплатил — проверить»**, чтобы забрать ссылку в VIP-канал.",
        reply_markup=kb,
        parse_mode="Markdown"
    )
    await call.answer()


@dp.callback_query(F.data.startswith("chk_"))
async def check_crypto_invoice(call: CallbackQuery):
    _, api_ver, inv_id = call.data.split("_", 2)

    if inv_id in issued_invoices:
        await call.answer("Ссылка по этому счету уже выдана выше в чате!", show_alert=True)
        return

    is_paid = False
    async with aiohttp.ClientSession() as session:
        if api_ver == "v1":
            headers = {"Authorization": f"Bearer {XROCKET_API_KEY}"}
            async with session.get(f"https://xrocket.exchange{inv_id}", headers=headers) as resp:
                data = await resp.json()
                is_paid = (data.get("status") == "paid")
        else:
            headers = {"Rocket-Pay-Key": XROCKET_API_KEY}
            async with session.get(f"https://xrocket.tg/{inv_id}", headers=headers) as resp:
                data = await resp.json()
                is_paid = (data.get("data", {}).get("status") == "paid")

    if is_paid:
        issued_invoices.add(inv_id)
        link = await create_vip_link()
        await call.message.edit_text(
            "✅ **Крипто-платеж успешно получен!**\n\n"
            f"Вот твоя личная одноразовая ссылка в VIP-канал:\n{link}",
            parse_mode="Markdown"
        )
    else:
        await call.answer("⏳ Оплата еще не найдена. Оплати счет в xRocket и нажми еще раз!", show_alert=True)


async def main():
    print("Бот успешно запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
