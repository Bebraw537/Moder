"""
Распознавание команд модерации на русском языке.
Например: "варн флуд", "бан спам навсегда", "мут 30 минут оффтоп".

Сообщение должно быть ОТВЕТОМ (reply) на сообщение пользователя,
которого нужно модерировать - так бот понимает, кого наказывать.
"""
from duration_parser import parse_duration

# Ключевые слова для каждой команды (включая падежи и опечатки)
WARN_WORDS = {"варн", "варню", "варнуть", "предупреждение", "предупредить", "ворн"}
BAN_WORDS = {"бан", "банить", "забанить", "кикнуть", "кик"}
MUTE_WORDS = {"мут", "мьют", "замутить", "замути", "заглушить"}
UNWARN_WORDS = {"снварн", "разварн", "анварн", "убрать_варн"}
UNBAN_WORDS = {"разбан", "анбан", "разбанить"}
UNMUTE_WORDS = {"размут", "анмут", "размутить"}
PROMOTE_WORDS = {"повысить", "повысь", "повышение"}
DEMOTE_WORDS = {"понизить", "понизь", "понижение"}

ACTION_MAP = {
    **{w: "warn" for w in WARN_WORDS},
    **{w: "ban" for w in BAN_WORDS},
    **{w: "mute" for w in MUTE_WORDS},
    **{w: "unban" for w in UNBAN_WORDS},
    **{w: "unmute" for w in UNMUTE_WORDS},
    **{w: "promote" for w in PROMOTE_WORDS},
    **{w: "demote" for w in DEMOTE_WORDS},
}

# Фразы профиля - "кто я" / "кто ты" (без учёта регистра, лишних пробелов и знаков)
WHOAMI_PHRASES = {"кто я", "кто я?", "кто я ?"}
WHOIS_PHRASES = {"кто ты", "кто ты?", "кто ты ?", "кто он", "кто она"}


def recognize_profile_phrase(text: str):
    """
    Проверяет, является ли сообщение фразой "кто я" или "кто ты".
    Возвращает "whoami" | "whois" | None.
    """
    if not text:
        return None
    normalized = " ".join(text.strip().lower().split())
    if normalized in WHOAMI_PHRASES:
        return "whoami"
    if normalized in WHOIS_PHRASES:
        return "whois"
    return None


def recognize_command(text: str):
    """
    Анализирует текст сообщения и определяет команду модерации.

    Возвращает dict с полями:
        action: "warn" | "ban" | "mute" | "unban" | "unmute" | None
        duration_seconds: int | None (None если не указано, 0 если "навсегда")
        reason: str (оставшийся текст после извлечения команды и времени)

    Если команда не распознана - action будет None.
    """
    if not text:
        return {"action": None, "duration_seconds": None, "reason": ""}

    words = text.strip().split()
    if not words:
        return {"action": None, "duration_seconds": None, "reason": ""}

    first_word = words[0].lower().strip(".,!?:")

    action = ACTION_MAP.get(first_word)
    if action is None:
        return {"action": None, "duration_seconds": None, "reason": "", "level": None}

    # Для promote/demote — извлекаем уровень (число от 0 до 7)
    if action in ("promote", "demote"):
        level = None
        if len(words) > 1 and words[1].isdigit():
            level = int(words[1])
        return {"action": "promote", "duration_seconds": None, "reason": "", "level": level}

    rest_text = " ".join(words[1:])
    duration_seconds, reason = parse_duration(rest_text)

    return {
        "action": action,
        "duration_seconds": duration_seconds,
        "reason": reason.strip(),
        "level": None,
    }
