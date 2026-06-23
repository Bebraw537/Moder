"""
Телеграм-бот модератор чата.

Поддерживает:
  - Команды: /warn /unwarn /warns /ban /unban /mute /unmute
  - Те же действия русскими словами в ответ (reply) на сообщение:
        варн флуд
        бан спам навсегда
        мут 30 минут оффтоп
        размут
        разбан
  - Красивые карточки-сообщения с эмодзи и инлайн-кнопками для быстрых
    обратных действий (разбанить / снять мут / снять варны).

Права на модерацию проверяются через реальный статус администратора
в группе Telegram (creator / administrator с нужными правами).

Запуск:
    1. pip install -r requirements.txt
    2. Создать файл .env с переменной BOT_TOKEN=ваш_токен_от_BotFather
    3. python bot.py
"""
import asyncio
import logging
import os
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, ChatPermissions, CallbackQuery, FSInputFile, ChatMemberUpdated
from aiogram.exceptions import TelegramBadRequest
from dotenv import load_dotenv

import database as db
import ranks
import ui
from duration_parser import parse_duration
from profile_card import generate_profile_card
from text_commands import recognize_command, recognize_profile_phrase

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
logger.info("Старт процесса. BOT_TOKEN найден: %s", bool(BOT_TOKEN))

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

async def is_admin(chat_id: int, user_id: int) -> bool:
    """Проверяет, является ли пользователь реальным админом/создателем чата."""
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
    except TelegramBadRequest:
        return False


async def can_warn(chat_id: int, user_id: int) -> bool:
    """Telegram-админы могут всё; остальным нужен ранг 'Модератор' и выше."""
    if await is_admin(chat_id, user_id):
        return True
    return ranks.can_warn(db.get_rank(chat_id, user_id))


async def can_ban_or_mute(chat_id: int, user_id: int) -> bool:
    """Telegram-админы могут всё; остальным нужен ранг 'Старший модератор' и выше."""
    if await is_admin(chat_id, user_id):
        return True
    return ranks.can_ban_or_mute(db.get_rank(chat_id, user_id))


async def track_member(message: Message):
    """Запоминает первое появление автора сообщения в чате (для 'в чате с')."""
    if message.chat.type in ("group", "supergroup") and message.from_user:
        db.touch_member(message.chat.id, message.from_user.id)


async def require_rank_and_target(message: Message, permission_check):
    """
    Общая проверка для команд модерации:
      - у отправителя должно быть достаточно прав (по переданной функции проверки)
      - команда должна быть ответом на сообщение целевого пользователя
    Возвращает target user или None (и сам отправляет сообщение об ошибке).
    """
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(ui.err_not_group())
        return None

    if not await permission_check(message.chat.id, message.from_user.id):
        await message.reply(ui.err_not_admin())
        return None

    if not message.reply_to_message:
        await message.reply(ui.err_need_reply())
        return None

    target = message.reply_to_message.from_user
    if target.is_bot:
        await message.reply(ui.err_target_is_bot())
        return None

    if await is_admin(message.chat.id, target.id):
        await message.reply(ui.err_target_is_admin())
        return None

    return target


# ---------------------------------------------------------------------------
# Действия модерации (общая логика для команд и текстовых триггеров)
# ---------------------------------------------------------------------------

async def do_warn(message: Message, target, reason: str):
    chat_id = message.chat.id
    count = db.add_warn(chat_id, target.id, reason or "не указана", message.from_user.id)
    max_warns = db.get_max_warns(chat_id)
    is_autoban = count >= max_warns

    if is_autoban:
        try:
            await bot.ban_chat_member(chat_id, target.id)
            db.reset_warns(chat_id, target.id)
        except TelegramBadRequest as e:
            await message.reply(ui.err_action_failed("автобан", e))
            return

    text = ui.warn_card(target, count, max_warns, reason, is_autoban)
    await message.reply(text, reply_markup=ui.warn_keyboard(target.id, is_autoban))


async def do_unwarn(message: Message, target):
    db.reset_warns(message.chat.id, target.id)
    await message.reply(ui.unwarn_card(target))


async def do_ban(message: Message, target, reason: str, duration_seconds):
    chat_id = message.chat.id
    until_date = None
    if duration_seconds:  # None или 0 = навсегда
        until_date = datetime.now() + timedelta(seconds=duration_seconds)

    try:
        await bot.ban_chat_member(chat_id, target.id, until_date=until_date)
    except TelegramBadRequest as e:
        await message.reply(ui.err_action_failed("бан", e))
        return

    await message.reply(
        ui.ban_card(target, reason, duration_seconds),
        reply_markup=ui.ban_keyboard(target.id),
    )


async def do_unban(chat_id: int, target_id: int) -> bool:
    try:
        await bot.unban_chat_member(chat_id, target_id, only_if_banned=True)
        return True
    except TelegramBadRequest:
        return False


async def do_mute(message: Message, target, reason: str, duration_seconds):
    chat_id = message.chat.id
    until_date = None
    if duration_seconds:  # None или 0 = навсегда
        until_date = datetime.now() + timedelta(seconds=duration_seconds)

    try:
        await bot.restrict_chat_member(
            chat_id,
            target.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until_date,
        )
    except TelegramBadRequest as e:
        await message.reply(ui.err_action_failed("мут", e))
        return

    await message.reply(
        ui.mute_card(target, reason, duration_seconds),
        reply_markup=ui.mute_keyboard(target.id),
    )


FULL_PERMISSIONS = ChatPermissions(
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_polls=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
)


async def do_unmute(chat_id: int, target_id: int) -> bool:
    try:
        await bot.restrict_chat_member(chat_id, target_id, permissions=FULL_PERMISSIONS)
        return True
    except TelegramBadRequest:
        return False


async def send_profile_card(message: Message, target, is_self: bool):
    """Генерирует и отправляет карточку профиля пользователя."""
    chat_id = message.chat.id
    level = db.get_rank(chat_id, target.id)
    target_is_admin = await is_admin(chat_id, target.id)

    first_seen_iso = db.get_first_seen(chat_id, target.id)
    if first_seen_iso:
        try:
            dt = datetime.fromisoformat(first_seen_iso)
            first_seen_text = dt.strftime("%d.%m.%Y")
        except ValueError:
            first_seen_text = "неизвестно"
    else:
        first_seen_text = "неизвестно"

    try:
        file_path = generate_profile_card(
            full_name=target.full_name or "Пользователь",
            username=target.username,
            user_id=target.id,
            rank_level=level,
            first_seen_text=first_seen_text,
            is_telegram_admin=target_is_admin,
        )
    except Exception as e:
        logger.exception("Не удалось сгенерировать карточку профиля: %s", e)
        await message.reply(ui.err_action_failed("создание карточки", e))
        return

    caption = ui.profile_caption(target, level, target_is_admin, is_self)
    photo = FSInputFile(file_path)
    await message.reply_photo(photo, caption=caption)

    try:
        os.remove(file_path)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Слеш-команды
# ---------------------------------------------------------------------------

@dp.message(Command("warn"))
async def cmd_warn(message: Message, command: CommandObject):
    target = await require_rank_and_target(message, can_warn)
    if not target:
        return
    reason = command.args or "не указана"
    await do_warn(message, target, reason)


@dp.message(Command("unwarn", "warns_reset"))
async def cmd_unwarn(message: Message):
    target = await require_rank_and_target(message, can_warn)
    if not target:
        return
    await do_unwarn(message, target)


@dp.message(Command("warns"))
async def cmd_warns(message: Message):
    if not message.reply_to_message:
        await message.reply(ui.err_need_reply())
        return
    target = message.reply_to_message.from_user
    warns = db.get_warns_list(message.chat.id, target.id)
    await message.reply(ui.warns_list_card(target, warns))


@dp.message(Command("ban"))
async def cmd_ban(message: Message, command: CommandObject):
    target = await require_rank_and_target(message, can_ban_or_mute)
    if not target:
        return
    duration_seconds, reason = parse_duration(command.args or "")
    await do_ban(message, target, reason, duration_seconds)


@dp.message(Command("unban"))
async def cmd_unban(message: Message):
    target = await require_rank_and_target(message, can_ban_or_mute)
    if not target:
        return
    ok = await do_unban(message.chat.id, target.id)
    if ok:
        await message.reply(ui.unban_card(target))
    else:
        await message.reply(ui.err_action_failed("разбан", "пользователь не был забанен"))


@dp.message(Command("mute"))
async def cmd_mute(message: Message, command: CommandObject):
    target = await require_rank_and_target(message, can_ban_or_mute)
    if not target:
        return
    duration_seconds, reason = parse_duration(command.args or "")
    await do_mute(message, target, reason, duration_seconds)


@dp.message(Command("unmute"))
async def cmd_unmute(message: Message):
    target = await require_rank_and_target(message, can_ban_or_mute)
    if not target:
        return
    ok = await do_unmute(message.chat.id, target.id)
    if ok:
        await message.reply(ui.unmute_card(target))
    else:
        await message.reply(ui.err_action_failed("снятие мута", "не удалось обновить права"))


@dp.message(Command("setmaxwarns"))
async def cmd_set_max_warns(message: Message, command: CommandObject):
    if not await is_admin(message.chat.id, message.from_user.id):
        await message.reply(ui.err_not_admin())
        return
    if not command.args or not command.args.strip().isdigit():
        await message.reply(ui.err_usage_setmaxwarns())
        return
    value = int(command.args.strip())
    db.set_max_warns(message.chat.id, value)
    await message.reply(ui.ok_setmaxwarns(value))


@dp.message(Command("setrank"))
async def cmd_set_rank(message: Message, command: CommandObject):
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(ui.err_not_group())
        return

    if not await is_admin(message.chat.id, message.from_user.id):
        await message.reply(ui.err_not_rank_setter())
        return

    if not message.reply_to_message:
        await message.reply(ui.err_usage_setrank())
        return

    args = (command.args or "").strip()
    if not args.isdigit():
        await message.reply(ui.err_usage_setrank())
        return

    level = int(args)
    if not ranks.is_valid_level(level):
        await message.reply(ui.err_usage_setrank())
        return

    target = message.reply_to_message.from_user
    if target.is_bot:
        await message.reply(ui.err_target_is_bot())
        return

    db.set_rank(message.chat.id, target.id, level, message.from_user.id)
    await message.reply(ui.rank_set_card(target, level))


@dp.message(Command("ranks"))
async def cmd_ranks(message: Message):
    await message.reply(ui.ranks_list_text())


@dp.message(Command("whoami"))
async def cmd_whoami(message: Message):
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(ui.err_not_group())
        return
    await track_member(message)
    await send_profile_card(message, message.from_user, is_self=True)


@dp.message(Command("whois"))
async def cmd_whois(message: Message):
    if message.chat.type not in ("group", "supergroup"):
        await message.reply(ui.err_not_group())
        return
    if not message.reply_to_message:
        await message.reply(ui.err_need_reply())
        return
    target = message.reply_to_message.from_user
    if target.is_bot:
        await message.reply(ui.err_target_is_bot())
        return
    await send_profile_card(message, target, is_self=False)


@dp.message(Command("help", "start"))
async def cmd_help(message: Message):
    await message.reply(ui.HELP_TEXT)


# ---------------------------------------------------------------------------
# Распознавание команд на русском языке (без слеша)
# ---------------------------------------------------------------------------

@dp.message(F.text & ~F.text.startswith("/"))
async def handle_text_command(message: Message):
    """
    Перехватывает обычные текстовые сообщения (не /команды) и проверяет:
      1. Не фраза ли это "кто я" / "кто ты" (профиль).
      2. Не начинается ли текст с русского слова-команды типа "варн", "бан", "мут"
         (требует ответа на сообщение нужного пользователя).
    Также попутно запоминает первое появление автора в чате.
    """
    await track_member(message)

    if message.chat.type not in ("group", "supergroup"):
        return

    # --- "кто я" / "кто ты" ---
    profile_action = recognize_profile_phrase(message.text)
    if profile_action == "whoami":
        await send_profile_card(message, message.from_user, is_self=True)
        return
    if profile_action == "whois":
        if not message.reply_to_message:
            await message.reply(ui.err_need_reply())
            return
        target = message.reply_to_message.from_user
        if target.is_bot:
            await message.reply(ui.err_target_is_bot())
            return
        await send_profile_card(message, target, is_self=False)
        return

    # --- модерация русскими словами (требует reply) ---
    if not message.reply_to_message:
        return

    parsed = recognize_command(message.text)
    action = parsed["action"]
    if action is None:
        return  # обычное сообщение, не команда модерации

    if action == "warn":
        permitted = await can_warn(message.chat.id, message.from_user.id)
    else:
        permitted = await can_ban_or_mute(message.chat.id, message.from_user.id)
    if not permitted:
        return  # тихо игнорируем недостаточный ранг, чтобы не мешать обычному чату

    target = message.reply_to_message.from_user
    if target.is_bot:
        await message.reply(ui.err_target_is_bot())
        return
    if await is_admin(message.chat.id, target.id):
        await message.reply(ui.err_target_is_admin())
        return

    reason = parsed["reason"]
    duration_seconds = parsed["duration_seconds"]

    if action == "warn":
        await do_warn(message, target, reason)
    elif action == "ban":
        await do_ban(message, target, reason, duration_seconds)
    elif action == "mute":
        await do_mute(message, target, reason, duration_seconds)
    elif action == "promote":
        if not await is_admin(message.chat.id, message.from_user.id):
            await message.reply(ui.err_not_rank_setter())
            return
        level = parsed.get("level")
        if level is None or not ranks.is_valid_level(level):
            await message.reply(ui.err_promote_usage())
            return
        db.set_rank(message.chat.id, target.id, level, message.from_user.id)
        await message.reply(ui.promote_card(target, level))
    elif action == "demote":
        if not await is_admin(message.chat.id, message.from_user.id):
            await message.reply(ui.err_not_rank_setter())
            return
        level = parsed.get("level")
        if level is None or not ranks.is_valid_level(level):
            await message.reply(ui.err_demote_usage())
            return
        db.set_rank(message.chat.id, target.id, level, message.from_user.id)
        await message.reply(ui.demote_card(target, level))
    elif action == "unban":
        ok = await do_unban(message.chat.id, target.id)
        if ok:
            await message.reply(ui.unban_card(target))
        else:
            await message.reply(ui.err_action_failed("разбан", "пользователь не был забанен"))
    elif action == "unmute":
        ok = await do_unmute(message.chat.id, target.id)
        if ok:
            await message.reply(ui.unmute_card(target))
        else:
            await message.reply(ui.err_action_failed("снятие мута", "не удалось обновить права"))


# ---------------------------------------------------------------------------
# Инлайн-кнопки под карточками (быстрый разбан / размут / снятие варнов)
# ---------------------------------------------------------------------------

@dp.callback_query(F.data.startswith(("unban:", "unmute:", "unwarn:")))
async def handle_callback(query: CallbackQuery):
    action, user_id_str = query.data.split(":")
    user_id = int(user_id_str)
    chat_id = query.message.chat.id

    if not await is_admin(chat_id, query.from_user.id):
        await query.answer("⛔ Только админы могут это нажимать.", show_alert=True)
        return

    try:
        target = await bot.get_chat(user_id)
    except TelegramBadRequest:
        target = None

    if action == "unban":
        ok = await do_unban(chat_id, user_id)
        if ok and target:
            await query.message.edit_text(ui.unban_card(target))
        await query.answer("Разбанен ✅" if ok else "Не удалось разбанить", show_alert=not ok)

    elif action == "unmute":
        ok = await do_unmute(chat_id, user_id)
        if ok and target:
            await query.message.edit_text(ui.unmute_card(target))
        await query.answer("Мут снят 🔊" if ok else "Не удалось снять мут", show_alert=not ok)

    elif action == "unwarn":
        db.reset_warns(chat_id, user_id)
        if target:
            await query.message.edit_text(ui.unwarn_card(target))
        await query.answer("Варны сняты ♻️")


# ---------------------------------------------------------------------------
# Новые участники — автоматически выдаём ранг «Участник»
# ---------------------------------------------------------------------------

@dp.chat_member()
async def on_chat_member_update(update: ChatMemberUpdated):
    """При вступлении нового участника выдаём ему ранг 'Участник' (уровень 0)."""
    old_status = update.old_chat_member.status
    new_status = update.new_chat_member.status

    # Пользователь вступил (был не в группе — теперь member/restricted)
    joined = (
        old_status in ("left", "kicked", "banned")
        and new_status in ("member", "restricted", "administrator", "creator")
    )
    if not joined:
        return

    user = update.new_chat_member.user
    if user.is_bot:
        return

    chat_id = update.chat.id
    join_level = ranks.DEFAULT_JOIN_LEVEL

    # Записываем ранг только если у человека ещё нет записи в БД
    existing = db.get_rank(chat_id, user.id)
    if existing == 0:  # 0 = дефолт (не назначен), выдаём «Участника»
        db.set_rank(chat_id, user.id, join_level, 0)
        db.touch_member(chat_id, user.id)

    try:
        await update.answer(ui.join_card(user, join_level))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

async def _run_dummy_http_server(port: int):
    """Открывает порт и просто отвечает 'OK' на любой запрос.

    Нужен только для того, чтобы хостинги типа pella.app, которые ждут
    HTTP-ответ на порту PORT для отметки приложения как "online", увидели
    живой процесс. Сам Telegram-бот при этом работает через polling и не
    зависит от этого сервера.
    """
    from aiohttp import web

    async def health(_request):
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()
    logger.info("Служебный HTTP-сервер запущен на порту %d (для статуса хостинга)", port)


async def main():
    if not BOT_TOKEN:
        logger.error(
            "BOT_TOKEN не найден! Добавьте переменную окружения BOT_TOKEN "
            "(в настройках хостинга, раздел Environment Variables) или "
            "файл .env со строкой BOT_TOKEN=ваш_токен."
        )
        raise RuntimeError("BOT_TOKEN не найден")

    db.init_db()
    logger.info("База данных готова. Запускаю бота...")

    webhook_url = os.getenv("WEBHOOK_URL", "").strip()
    port_env = os.getenv("PORT", "").strip()

    if webhook_url:
        # ── Webhook-режим: хостинг сам присылает обновления на наш URL ────
        from aiohttp import web
        from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

        WEBHOOK_PATH = "/webhook"
        WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "supersecrettoken")
        PORT = int(port_env or 8080)

        await bot.set_webhook(
            url=webhook_url + WEBHOOK_PATH,
            secret_token=WEBHOOK_SECRET,
            allowed_updates=["message", "callback_query", "chat_member"],
            drop_pending_updates=True,
        )
        logger.info("Webhook установлен: %s%s", webhook_url, WEBHOOK_PATH)

        app = web.Application()
        handler = SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=WEBHOOK_SECRET)
        handler.register(app, path=WEBHOOK_PATH)
        setup_application(app, dp, bot=bot)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host="0.0.0.0", port=PORT)
        await site.start()
        logger.info("Webhook-сервер запущен на порту %d", PORT)

        # Держим сервер живым
        await asyncio.Event().wait()
    else:
        # ── Polling-режим, но с открытым портом для хостинга ──────────────
        # Если хостинг (как pella.app) даёт переменную PORT и ждёт ответ
        # на ней, чтобы считать приложение "online" — открываем её отдельным
        # служебным сервером. Сам бот при этом работает через polling.
        await bot.delete_webhook(drop_pending_updates=True)

        if port_env:
            try:
                await _run_dummy_http_server(int(port_env))
            except Exception as e:
                logger.warning("Не удалось открыть служебный порт %s: %s", port_env, e)

        logger.info("Бот запускается в режиме polling...")
        await dp.start_polling(bot, allowed_updates=["message", "callback_query", "chat_member"])


if __name__ == "__main__":
    asyncio.run(main())
