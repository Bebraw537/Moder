"""
Парсинг длительности времени из текста.
Понимает форматы: 10м, 10мин, 2ч, 2час, 1д, 1день, 30s, 5h, 1d и т.д.
Также понимает слова: "час", "минуту", "день", "навсегда", "forever".
"""
import re

# Соответствие суффиксов количеству секунд
UNIT_SECONDS = {
    "с": 1, "сек": 1, "секунд": 1, "секунду": 1, "секунды": 1, "s": 1, "sec": 1,
    "м": 60, "мин": 60, "минут": 60, "минуту": 60, "минуты": 60, "min": 60, "m": 60,
    "ч": 3600, "час": 3600, "часов": 3600, "часа": 3600, "h": 3600, "hour": 3600,
    "д": 86400, "дн": 86400, "день": 86400, "дня": 86400, "дней": 86400, "d": 86400, "day": 86400,
    "н": 604800, "нед": 604800, "неделя": 604800, "недель": 604800, "недели": 604800, "w": 604800, "week": 604800,
}

# Сортируем суффиксы по длине (от длинных к коротким), чтобы "часов" не спутать с "ч"
SORTED_UNITS = sorted(UNIT_SECONDS.keys(), key=len, reverse=True)

# Слова, означающие "навсегда" / перманентно
FOREVER_WORDS = {"навсегда", "вечно", "forever", "perm", "permanent", "перманент", "перманентно"}


def parse_duration(text: str):
    """
    Ищет в тексте упоминание длительности.
    Возвращает (seconds, remaining_text) где remaining_text - текст без найденной длительности.
    Если длительность не найдена - (None, text).
    Если найдено слово "навсегда" - (0, remaining_text), 0 означает перманентно.
    """
    if not text:
        return None, text

    words = text.split()
    remaining_words = []
    found_seconds = None

    for word in words:
        lower_word = word.lower().strip(".,!?")

        if lower_word in FOREVER_WORDS:
            found_seconds = 0  # 0 = навсегда
            continue

        # Паттерн "число+буквы" слитно: 10м, 2ч, 30мин
        match = re.fullmatch(r"(\d+)([а-яa-z]+)", lower_word)
        if match:
            number, unit = match.groups()
            unit_seconds = _match_unit(unit)
            if unit_seconds:
                found_seconds = int(number) * unit_seconds
                continue

        # Паттерн "число" + следующее слово как единица: "10 минут"
        remaining_words.append(word)

    # Второй проход: ищем "число" отдельно, потом единицу отдельным словом
    if found_seconds is None:
        i = 0
        new_remaining = []
        skip_next = False
        for i, word in enumerate(remaining_words):
            if skip_next:
                skip_next = False
                continue
            lower_word = word.lower().strip(".,!?")
            if lower_word.isdigit() and i + 1 < len(remaining_words):
                next_word = remaining_words[i + 1].lower().strip(".,!?")
                unit_seconds = _match_unit(next_word)
                if unit_seconds:
                    found_seconds = int(lower_word) * unit_seconds
                    skip_next = True
                    continue
            new_remaining.append(word)
        remaining_words = new_remaining

    remaining_text = " ".join(remaining_words).strip()
    return found_seconds, remaining_text


def _match_unit(unit: str):
    """Находит количество секунд для текстовой единицы измерения."""
    unit = unit.lower()
    for suffix in SORTED_UNITS:
        if unit == suffix or unit.startswith(suffix):
            return UNIT_SECONDS[suffix]
    return None


def format_duration(seconds: int) -> str:
    """Форматирует секунды в читаемую строку на русском."""
    if seconds == 0:
        return "навсегда"
    if seconds < 60:
        return f"{seconds} сек"
    if seconds < 3600:
        return f"{seconds // 60} мин"
    if seconds < 86400:
        return f"{seconds // 3600} ч"
    return f"{seconds // 86400} дн"
