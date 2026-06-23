"""
Система рангов модераторской команды чата.

7 уровней (от младшего к старшему):
    1. Стажёр
    2. Модератор
    3. Старший модератор
    4. Заместитель администратора
    5. Администратор
    6. Заместитель создателя
    7. Создатель

Ранги хранятся в базе и назначаются командой /setrank.
Назначать ранги могут только реальные администраторы/создатель чата
в Telegram (это отдельно от самого ранга — Telegram-права это "ключи от
квартиры", ранг — это "должность в команде").

Право банить/мутить/варнить привязано к рангу:
    - варн: с ранга "Модератор" (уровень 2) и выше
    - бан / мут: с ранга "Старший модератор" (уровень 3) и выше
    - назначать ранги: только реальные Telegram-админы/создатель
"""

RANKS = {
    0: {"name": "Участник", "emoji": "👤"},
    1: {"name": "Стажёр", "emoji": "🌱"},
    2: {"name": "Модератор", "emoji": "🛡"},
    3: {"name": "Старший модератор", "emoji": "🛡⭐"},
    4: {"name": "Заместитель администратора", "emoji": "🎖"},
    5: {"name": "Администратор", "emoji": "👮"},
    6: {"name": "Заместитель создателя", "emoji": "💠"},
    7: {"name": "Создатель", "emoji": "👑"},
}

MIN_LEVEL = 0
MAX_LEVEL = 7

# Ранг, который выдаётся новым участникам при вступлении в чат
DEFAULT_JOIN_LEVEL = 0  # Участник

# Минимальные уровни ранга, необходимые для действий
LEVEL_FOR_WARN = 2   # Модератор и выше
LEVEL_FOR_BAN_MUTE = 3  # Старший модератор и выше


def rank_name(level: int) -> str:
    info = RANKS.get(level)
    return info["name"] if info else "Неизвестный ранг"


def rank_emoji(level: int) -> str:
    info = RANKS.get(level)
    return info["emoji"] if info else "❓"


def rank_label(level: int) -> str:
    """Эмодзи + название ранга, для вывода в сообщениях."""
    return f"{rank_emoji(level)} {rank_name(level)}"


def is_valid_level(level: int) -> bool:
    return MIN_LEVEL <= level <= MAX_LEVEL


def can_warn(level: int) -> bool:
    return level >= LEVEL_FOR_WARN


def can_ban_or_mute(level: int) -> bool:
    return level >= LEVEL_FOR_BAN_MUTE


def ranks_help_text() -> str:
    """Текст со списком всех рангов для команды /ranks или справки."""
    lines = ["🏆 <b>Ранги модераторской команды</b>", "┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄"]
    for level in range(MAX_LEVEL, MIN_LEVEL - 1, -1):
        lines.append(f"{level}. {rank_label(level)}")
    return "\n".join(lines)
