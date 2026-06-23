"""
Генерация PNG-карточки профиля пользователя для команд "Кто я" / "Кто ты".

Карточка содержит: имя, юз-айди, ранг (с цветом и эмодзи-иконкой ранга),
дату первого появления в чате. Картинка рисуется через Pillow прямо на
лету и отправляется как фото, без сохранения постоянных файлов на диск
(используется временная папка).
"""
import os
import platform
import tempfile
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont, ImageFilter

import ranks

WIDTH, HEIGHT = 1000, 540

# Цвет фона-градиента подбирается по уровню ранга: чем выше ранг, тем
# "теплее" и наряднее цвета.
RANK_COLORS = {
    0: ((50, 50, 60), (35, 35, 45)),       # Участник — тёмно-серый
    1: ((45, 52, 64), (35, 40, 50)),       # Стажёр — серо-синий, скромный
    2: ((30, 80, 120), (20, 55, 85)),      # Модератор — синий
    3: ((20, 110, 110), (15, 75, 75)),     # Старший модератор — бирюзовый
    4: ((90, 60, 150), (60, 35, 110)),     # Зам. администратора — фиолетовый
    5: ((160, 90, 30), (115, 60, 15)),     # Администратор — оранжевый
    6: ((150, 30, 90), (100, 15, 60)),     # Зам. создателя — малиновый
    7: ((180, 140, 30), (120, 90, 10)),    # Создатель — золотой
}


def _find_font(bold: bool = False, size: int = 40) -> ImageFont.FreeTypeFont:
    """
    Сначала пробует шрифты из папки проекта (DejaVuSans — есть кириллица).
    Если не найдены — ищет системные. Так бот работает одинаково на любом хосте.
    """
    # Папка, где лежит этот файл (profile_card.py) = папка проекта
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Шрифты, положенные рядом с кодом
    bundled = [
        os.path.join(base_dir, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
    ]

    candidates_linux = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold
        else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ]
    candidates_windows = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]
    candidates_mac = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold
        else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]

    system = platform.system()
    if system == "Windows":
        candidates = bundled + candidates_windows + candidates_linux + candidates_mac
    elif system == "Darwin":
        candidates = bundled + candidates_mac + candidates_linux + candidates_windows
    else:
        candidates = bundled + candidates_linux + candidates_mac + candidates_windows

    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue

    return ImageFont.load_default()


def _vertical_gradient(width, height, top_color, bottom_color):
    base = Image.new("RGB", (width, height), top_color)
    top = Image.new("RGB", (width, height), bottom_color)
    mask = Image.new("L", (width, height))
    mask_data = []
    for y in range(height):
        mask_data.extend([int(255 * (y / height))] * width)
    mask.putdata(mask_data)
    base.paste(top, (0, 0), mask)
    return base


def generate_profile_card(
    full_name: str,
    username: str | None,
    user_id: int,
    rank_level: int,
    first_seen_text: str,
    is_telegram_admin: bool,
) -> str:
    """
    Генерирует PNG-карточку и сохраняет во временный файл.
    Возвращает путь к файлу (его нужно отправить, а после — можно удалить).
    """
    top_color, bottom_color = RANK_COLORS.get(rank_level, RANK_COLORS[0])
    img = _vertical_gradient(WIDTH, HEIGHT, top_color, bottom_color).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Декоративные полупрозрачные круги на фоне
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.ellipse([WIDTH - 260, -120, WIDTH + 140, 280], fill=(255, 255, 255, 18))
    odraw.ellipse([-160, HEIGHT - 220, 220, HEIGHT + 160], fill=(255, 255, 255, 12))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    font_title = _find_font(bold=True, size=54)
    font_rank = _find_font(bold=True, size=34)
    font_label = _find_font(bold=False, size=26)
    font_value = _find_font(bold=True, size=30)
    font_small = _find_font(bold=False, size=22)

    padding_x = 60
    max_title_width = WIDTH - padding_x * 2 - 40

    # Если имя слишком длинное для одной строки — уменьшаем шрифт, пока не впишется
    title_size = 54
    while title_size > 26:
        font_title = _find_font(bold=True, size=title_size)
        bbox = draw.textbbox((0, 0), full_name, font=font_title)
        if bbox[2] - bbox[0] <= max_title_width:
            break
        title_size -= 4

    # Если совсем не помогло (очень длинное имя) — обрезаем с многоточием
    bbox = draw.textbbox((0, 0), full_name, font=font_title)
    if bbox[2] - bbox[0] > max_title_width:
        truncated = full_name
        while truncated and draw.textbbox((0, 0), truncated + "…", font=font_title)[2] > max_title_width:
            truncated = truncated[:-1]
        full_name = truncated + "…" if truncated != full_name else full_name

    # Имя пользователя
    draw.text((padding_x, 50), full_name, font=font_title, fill=(255, 255, 255))

    # Username под именем, если есть
    if username:
        draw.text((padding_x, 122), f"@{username}", font=font_small, fill=(255, 255, 255, 200))

    # Плашка с рангом (без эмодзи — Pillow не рисует цветные эмодзи надёжно,
    # используем текстовые звёздочки как индикатор уровня)
    level_stars = "★" * min(rank_level, 7)
    rank_text = ranks.rank_name(rank_level)
    rank_bbox = draw.textbbox((0, 0), rank_text, font=font_rank)
    rank_w = rank_bbox[2] - rank_bbox[0]
    rank_h = rank_bbox[3] - rank_bbox[1]
    badge_pad_x, badge_pad_y = 28, 16
    badge_x0, badge_y0 = padding_x, 175
    badge_x1 = badge_x0 + rank_w + badge_pad_x * 2
    badge_y1 = badge_y0 + rank_h + badge_pad_y * 2
    draw.rounded_rectangle(
        [badge_x0, badge_y0, badge_x1, badge_y1],
        radius=18,
        fill=(255, 255, 255, 235),
    )
    draw.text(
        (badge_x0 + badge_pad_x, badge_y0 + badge_pad_y - 4),
        rank_text,
        font=font_rank,
        fill=(40, 40, 40),
    )
    # Звёзды уровня рисуем под плашкой
    draw.text((badge_x0, badge_y1 + 14), level_stars, font=font_label, fill=(255, 255, 255))

    # Разделительная линия
    line_y = badge_y1 + 60
    draw.line([(padding_x, line_y), (WIDTH - padding_x, line_y)], fill=(255, 255, 255, 90), width=2)

    # Блок с данными: ID и дата
    info_y = line_y + 35
    draw.text((padding_x, info_y), "ID ПОЛЬЗОВАТЕЛЯ", font=font_label, fill=(255, 255, 255, 160))
    draw.text((padding_x, info_y + 32), str(user_id), font=font_value, fill=(255, 255, 255))

    draw.text((padding_x, info_y + 95), "В ЧАТЕ С", font=font_label, fill=(255, 255, 255, 160))
    draw.text((padding_x, info_y + 127), first_seen_text, font=font_value, fill=(255, 255, 255))

    # Метка "Администратор Telegram" в углу, если применимо
    if is_telegram_admin:
        admin_text = "АДМИН ЧАТА"
        abbox = draw.textbbox((0, 0), admin_text, font=font_label)
        aw = abbox[2] - abbox[0]
        ax1 = WIDTH - 50
        ax0 = ax1 - aw - 32
        ay0, ay1 = 50, 90
        draw.rounded_rectangle([ax0, ay0, ax1, ay1], radius=14, fill=(255, 255, 255, 200))
        draw.text((ax0 + 16, ay0 + 7), admin_text, font=font_label, fill=(60, 40, 10))

    tmp_dir = tempfile.gettempdir()
    file_path = os.path.join(tmp_dir, f"profile_card_{user_id}_{rank_level}.png")
    img.save(file_path, "PNG")
    return file_path
