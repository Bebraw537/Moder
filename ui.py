"""
Красивое оформление сообщений бота: тексты-шаблоны и инлайн-кнопки.
Вынесено в отдельный модуль, чтобы не загромождать основную логику.
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from duration_parser import format_duration
import ranks

DIVIDER = "┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄"


def mention(user) -> str:
    """HTML-упоминание пользователя."""
    name = user.full_name or "Пользователь"
    return f'<a href="tg://user?id={user.id}">{name}</a>'


def _reason_line(reason: str) -> str:
    return reason if reason and reason.strip() else "не указана"


# ---------------------------------------------------------------------------
# Карточки действий
# ---------------------------------------------------------------------------

def warn_card(target, count: int, max_warns: int, reason: str, is_autoban: bool) -> str:
    bar = "🟥" * count + "⬜" * max(0, max_warns - count)
    lines = [
        f"⚠️ <b>ПРЕДУПРЕЖДЕНИЕ</b>",
        DIVIDER,
        f"👤 Кому: {mention(target)}",
        f"📝 Причина: <i>{_reason_line(reason)}</i>",
        f"📊 Варны: {bar}  {count}/{max_warns}",
    ]
    if is_autoban:
        lines.append(DIVIDER)
        lines.append(f"🚫 <b>Лимит превышен — автобан!</b>")
    return "\n".join(lines)


def ban_card(target, reason: str, duration_seconds) -> str:
    duration_text = "♾️ навсегда" if not duration_seconds else f"⏱ {format_duration(duration_seconds)}"
    return "\n".join([
        f"🚫 <b>БАН</b>",
        DIVIDER,
        f"👤 Кому: {mention(target)}",
        f"📝 Причина: <i>{_reason_line(reason)}</i>",
        f"⏳ Срок: {duration_text}",
    ])


def unban_card(target) -> str:
    return f"✅ {mention(target)} <b>разбанен</b> и может вернуться в чат."


def mute_card(target, reason: str, duration_seconds) -> str:
    duration_text = "♾️ навсегда" if not duration_seconds else f"⏱ {format_duration(duration_seconds)}"
    return "\n".join([
        f"🔇 <b>МУТ</b>",
        DIVIDER,
        f"👤 Кому: {mention(target)}",
        f"📝 Причина: <i>{_reason_line(reason)}</i>",
        f"⏳ Срок: {duration_text}",
    ])


def unmute_card(target) -> str:
    return f"🔊 С {mention(target)} <b>снят мут</b>, может писать снова."


def unwarn_card(target) -> str:
    return f"♻️ С {mention(target)} <b>сняты все предупреждения</b>."


def warns_list_card(target, warns) -> str:
    if not warns:
        return f"✅ У {mention(target)} нет предупреждений."
    lines = [f"📋 <b>Предупреждения</b> — {mention(target)}", DIVIDER]
    for i, (reason, created_at) in enumerate(warns, 1):
        lines.append(f"{i}. <i>{reason}</i> · {created_at[:16].replace('T', ' ')}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Сообщения об ошибках / отказах
# ---------------------------------------------------------------------------

def err_not_group() -> str:
    return "❗️ Эта команда работает только в группах."


def err_not_admin() -> str:
    return "⛔ Эта команда доступна только администраторам чата."


def err_need_reply() -> str:
    return (
        "↩️ <b>Нужен ответ на сообщение</b>\n"
        f"{DIVIDER}\n"
        "Ответьте (reply) этой командой на сообщение нужного пользователя."
    )


def err_target_is_bot() -> str:
    return "🤖 Нельзя модерировать ботов."


def err_target_is_admin() -> str:
    return "🛡 Нельзя модерировать администраторов чата."


def err_action_failed(action: str, error) -> str:
    return f"❌ Не удалось выполнить «{action}»: <code>{error}</code>"


def err_usage_setmaxwarns() -> str:
    return "ℹ️ Использование: <code>/setmaxwarns 3</code>"


def ok_setmaxwarns(value: int) -> str:
    return f"⚙️ Лимит предупреждений установлен: <b>{value}</b>"


def err_usage_setrank() -> str:
    levels = "\n".join(f"{lvl} — {ranks.rank_name(lvl)}" for lvl in range(0, 8))
    return (
        "ℹ️ Использование: ответьте на сообщение пользователя командой\n"
        "<code>/setrank N</code>, где N — уровень от 0 до 7:\n"
        f"{DIVIDER}\n{levels}"
    )


def err_not_rank_setter() -> str:
    return "⛔ Назначать ранги может только администратор или создатель чата."


def err_insufficient_rank(required_level: int) -> str:
    return (
        f"⛔ Недостаточный ранг для этого действия.\n"
        f"Нужен ранг: <b>{ranks.rank_name(required_level)}</b> и выше."
    )


def promote_card(target, level: int) -> str:
    return "\n".join([
        f"🏆 <b>ПОВЫШЕНИЕ</b>",
        DIVIDER,
        f"👤 Кому: {mention(target)}",
        f"🎗 Новый ранг: <b>{ranks.rank_label(level)}</b>",
    ])


def join_card(target, level: int) -> str:
    return (
        f"👋 {mention(target)} вступил(а) в чат!\n"
        f"🎗 Ранг: <b>{ranks.rank_label(level)}</b>"
    )


def demote_card(target, level: int) -> str:
    return "\n".join([
        f"📉 <b>ПОНИЖЕНИЕ</b>",
        DIVIDER,
        f"👤 Кому: {mention(target)}",
        f"🎗 Новый ранг: <b>{ranks.rank_label(level)}</b>",
    ])


def err_demote_usage() -> str:
    levels = "\n".join(f"{lvl} — {ranks.rank_name(lvl)}" for lvl in range(0, 8))
    return (
        "ℹ️ Использование: ответьте на сообщение и напишите\n"
        "<b>Понизить N</b>, где N — уровень от 0 до 7:\n"
        f"{DIVIDER}\n{levels}"
    )



    levels = "\n".join(f"{lvl} — {ranks.rank_name(lvl)}" for lvl in range(0, 8))
    return (
        "ℹ️ Использование: ответьте на сообщение и напишите\n"
        "<b>Повысить N</b>, где N — уровень от 0 до 7:\n"
        f"{DIVIDER}\n{levels}"
    )



    return "\n".join([
        f"🏆 <b>Новый ранг назначен</b>",
        DIVIDER,
        f"👤 Кому: {mention(target)}",
        f"🎗 Ранг: <b>{ranks.rank_name(level)}</b> (уровень {level})",
    ])


def ranks_list_text() -> str:
    return ranks.ranks_help_text()


# ---------------------------------------------------------------------------
# Инлайн-кнопки
# ---------------------------------------------------------------------------

def ban_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Разбанить", callback_data=f"unban:{user_id}")
    ]])


def mute_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔊 Снять мут", callback_data=f"unmute:{user_id}")
    ]])


def warn_keyboard(user_id: int, is_autoban: bool) -> InlineKeyboardMarkup:
    if is_autoban:
        return ban_keyboard(user_id)
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="♻️ Снять варны", callback_data=f"unwarn:{user_id}")
    ]])


# ---------------------------------------------------------------------------
# Подпись к карточке профиля ("Кто я" / "Кто ты")
# ---------------------------------------------------------------------------

def profile_caption(target, level: int, is_telegram_admin: bool, is_self: bool) -> str:
    who = "Твой профиль" if is_self else f"Профиль {mention(target)}"
    lines = [
        f"🪪 <b>{who}</b>",
        DIVIDER,
        f"🎗 Ранг: <b>{ranks.rank_name(level)}</b>",
    ]
    if is_telegram_admin:
        lines.append("⭐ Администратор чата Telegram")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Справка
# ---------------------------------------------------------------------------

HELP_TEXT = f"""🛠 <b>Бот-модератор чата</b>
{DIVIDER}
Большинство команд ниже применяются <b>ответом (reply)</b> на сообщение нужного пользователя.

⚠️ <code>/warn [причина]</code> — выдать предупреждение (с ранга «Модератор»)
♻️ <code>/unwarn</code> — снять все предупреждения
📋 <code>/warns</code> — посмотреть предупреждения

🚫 <code>/ban [время] [причина]</code> — забанить (с ранга «Старший модератор»)
✅ <code>/unban</code> — разбанить

🔇 <code>/mute [время] [причина]</code> — замутить (с ранга «Старший модератор»)
🔊 <code>/unmute</code> — снять мут

⚙️ <code>/setmaxwarns N</code> — после скольки варнов автобан

{DIVIDER}
🏆 <b>Ранги команды</b>

🎗 <code>/setrank N</code> — назначить ранг (только для админов чата)
📜 <code>/ranks</code> — список всех рангов
🪪 <code>Кто я</code> — твой профиль с рангом и карточкой
🪪 <code>Кто ты</code> — профиль того, кому ответили (reply)

👤 При вступлении в чат автоматически выдаётся ранг <b>Участник</b>

{DIVIDER}
✍️ <b>Модерация обычными словами</b> (тоже ответом на сообщение):

варн флуд
бан спам навсегда
бан 7 дней реклама
мут 30 минут оффтоп
мут 1ч спам
размут
разбан
<b>Повысить N</b> — повысить ранг до уровня N (0–7), только для админов
<b>Понизить N</b> — понизить ранг до уровня N (0–7), только для админов

⏱ Время: <code>10м</code>, <code>30мин</code>, <code>2ч</code>, <code>1д</code>, <code>1неделя</code>, «30 минут» или слово «навсегда»."""
