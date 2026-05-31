import math
import random
from io import BytesIO
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from db.models import User
from services.xp_service import get_progress

WIDTH, HEIGHT = 1080, 1920
BOT_URL = "https://t.me/engspeech_bot"

# Палитра
BG_TOP = (8, 14, 30)
BG_MID = (30, 18, 70)
BG_BOTTOM = (10, 12, 28)
ACCENT = (74, 222, 128)
ACCENT_DIM = (74, 222, 128, 40)
ACCENT_GLOW = (74, 222, 128, 120)
COIN = (250, 204, 21)
STREAK = (251, 113, 50)
CHAT_BLUE = (96, 165, 250)
TEXT = (255, 255, 255)
MUTED = (180, 190, 220)
DIM = (90, 100, 140)
CARD_BG = (22, 28, 50)
CTA_BG = (8, 10, 22)

LEVEL_DESCRIPTIONS = {
    "A1": "Beginner",
    "A2": "Elementary",
    "B1": "Intermediate",
    "B2": "Upper-Intermediate",
    "C1": "Advanced",
    "C2": "Mastery",
}

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT_REGULAR
    if not Path(path).exists():
        path = FONT_REGULAR
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _gradient(w: int, h: int, stops: list) -> Image.Image:
    """Многоступенчатый градиент по вертикали. stops = [(color, position 0..1)]"""
    img = Image.new("RGB", (1, h))
    px = img.load()
    for y in range(h):
        ratio = y / h
        # найти между какими стопами
        for i in range(len(stops) - 1):
            c1, p1 = stops[i]
            c2, p2 = stops[i + 1]
            if p1 <= ratio <= p2:
                t = (ratio - p1) / (p2 - p1) if p2 > p1 else 0
                px[0, y] = (
                    int(c1[0] * (1 - t) + c2[0] * t),
                    int(c1[1] * (1 - t) + c2[1] * t),
                    int(c1[2] * (1 - t) + c2[2] * t),
                )
                break
        else:
            px[0, y] = stops[-1][0]
    return img.resize((w, h))


def _draw_upward_arrows(img: Image.Image, count: int = 30):
    """Фоновой паттерн — стрелки вверх (growth)."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = random.Random(1337)
    for _ in range(count):
        x = rng.randint(0, WIDTH)
        y = rng.randint(0, HEIGHT)
        s = rng.randint(30, 110)
        alpha = rng.randint(8, 30)
        color = (74, 222, 128, alpha)
        # вытянутая стрелка вверх — два треугольника
        d.polygon([(x, y), (x - s * 0.6, y + s), (x + s * 0.6, y + s)], fill=color)
        d.polygon([(x, y + s * 0.7), (x - s * 0.4, y + s * 1.7), (x + s * 0.4, y + s * 1.7)], fill=color)
    img.alpha_composite(layer)


def _glow(img: Image.Image, cx: int, cy: int, r: int, color, blur: int = 80):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def _text_w(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _text_size(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _center(draw, y, text, font, color, w=WIDTH):
    tw = _text_w(draw, text, font)
    draw.text(((w - tw) // 2, y), text, font=font, fill=color)


def _make_qr(url: str, size: int = 220) -> Image.Image:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color=(20, 25, 50), back_color="white").convert("RGBA")
    return img.resize((size, size), Image.LANCZOS)


def generate_progress_card(user: User) -> bytes:
    # ── Фон с многоступенчатым градиентом ─────────────────────────────────────
    img = _gradient(WIDTH, HEIGHT, [
        (BG_TOP, 0.0),
        (BG_MID, 0.55),
        (BG_BOTTOM, 1.0),
    ]).convert("RGBA")

    # Декор: стрелки роста + светящиеся блобы
    _draw_upward_arrows(img, count=35)
    _glow(img, 180, 250, 280, (94, 120, 220, 70), blur=120)
    _glow(img, WIDTH - 100, 1100, 340, (160, 80, 220, 55), blur=140)

    draw = ImageDraw.Draw(img)

    # ── Header: лого + бренд (компактно сверху слева) ─────────────────────────
    logo_path = Path(__file__).parent.parent / "assets" / "logo_icon.png"
    header_y = 70
    logo_h = 110
    text_x = 80
    if logo_path.exists():
        try:
            logo = Image.open(logo_path).convert("RGBA")
            ratio = logo_h / logo.height
            logo = logo.resize((int(logo.width * ratio), logo_h), Image.LANCZOS)
            img.paste(logo, (60, header_y), logo)
            text_x = 60 + logo.width + 20
        except Exception:
            pass

    f_brand = _font(58)
    f_handle = _font(34, bold=False)
    draw.text((text_x, header_y + 15), "EngSpeech", font=f_brand, fill=TEXT)
    handle = f"@{user.username}" if user.username else user.first_name
    draw.text((text_x, header_y + 80), handle, font=f_handle, fill=MUTED)

    # Тонкая разделительная линия под хедером
    draw.line((60, 240, WIDTH - 60, 240), fill=(94, 120, 220, 80), width=2)

    # ── Главный hero-блок: огромный уровень ───────────────────────────────────
    # Лейбл сверху
    f_label = _font(36)
    label = "MY LEVEL"
    lw = _text_w(draw, label, f_label)
    draw.text(((WIDTH - lw) // 2, 320), label, font=f_label, fill=ACCENT)
    # маленькая полоска под лейблом
    draw.rounded_rectangle(((WIDTH // 2) - 60, 380, (WIDTH // 2) + 60, 388), radius=4, fill=ACCENT)

    # Свечение под кругом
    cx, cy = WIDTH // 2, 720
    _glow(img, cx, cy, 280, ACCENT_GLOW, blur=80)

    # Большой круг с уровнем
    R = 240
    draw.ellipse((cx - R, cy - R, cx + R, cy + R), outline=ACCENT, width=8)
    draw.ellipse((cx - R + 24, cy - R + 24, cx + R - 24, cy + R - 24), outline=(74, 222, 128, 100), width=2)

    level_text = user.level if user.level else "A1"
    f_level = _font(280)
    lw, lh = _text_size(draw, level_text, f_level)
    # центрируем визуально (PIL ставит текст с отступом сверху)
    draw.text((cx - lw // 2, cy - 200), level_text, font=f_level, fill=TEXT)

    # Описание уровня
    f_desc = _font(56)
    _center(draw, cy + R + 50, LEVEL_DESCRIPTIONS.get(user.level, ""), f_desc, TEXT)

    # Путь A1...C2
    levels = ["A1", "A2", "B1", "B2", "C1", "C2"]
    cur_idx = levels.index(user.level) if user.level in levels else 0
    path_y = cy + R + 160
    spacing = 110
    total_w = spacing * (len(levels) - 1)
    sx = (WIDTH - total_w) // 2
    f_path = _font(30)
    for i, lvl in enumerate(levels):
        x = sx + i * spacing
        if i < cur_idx:
            draw.ellipse((x - 16, path_y - 16, x + 16, path_y + 16), fill=ACCENT)
        elif i == cur_idx:
            draw.ellipse((x - 22, path_y - 22, x + 22, path_y + 22), outline=ACCENT, width=4)
            draw.ellipse((x - 12, path_y - 12, x + 12, path_y + 12), fill=ACCENT)
        else:
            draw.ellipse((x - 14, path_y - 14, x + 14, path_y + 14), fill=DIM)
        tw = _text_w(draw, lvl, f_path)
        draw.text((x - tw // 2, path_y + 30), lvl, font=f_path, fill=TEXT if i <= cur_idx else DIM)

    # ── Прогресс-бар ──────────────────────────────────────────────────────────
    prog = get_progress(user)
    bar_y = 1340
    bar_label = f"PROGRESS TO {prog['next']}" if not prog["is_max"] else "MAX LEVEL"
    _center(draw, bar_y - 55, bar_label, _font(34), MUTED)

    bar_x1, bar_x2 = 120, WIDTH - 120
    bar_h = 48
    draw.rounded_rectangle((bar_x1, bar_y, bar_x2, bar_y + bar_h), radius=24, fill=(38, 48, 80))
    if not prog["is_max"] and prog["percent"] > 0:
        fw = int((bar_x2 - bar_x1) * prog["percent"] / 100)
        if fw >= bar_h:
            draw.rounded_rectangle((bar_x1, bar_y, bar_x1 + fw, bar_y + bar_h), radius=24, fill=ACCENT)
            # блик
            draw.rounded_rectangle((bar_x1 + 10, bar_y + 8, bar_x1 + fw - 10, bar_y + 18), radius=8, fill=(140, 245, 175))

    xp_text = (
        f"{prog['in_level']} / {prog['needed']} XP  ·  {prog['percent']}%"
        if not prog["is_max"] else f"{user.xp} XP TOTAL"
    )
    _center(draw, bar_y + bar_h + 25, xp_text, _font(32, bold=False), TEXT)

    # ── Стат-карточки ─────────────────────────────────────────────────────────
    stats_y = 1500
    card_w = (WIDTH - 240) // 3
    gap = 30
    stats = [
        (str(user.xp), "TOTAL XP", COIN),
        (str(user.streak), "DAY STREAK", STREAK),
        (str(user.messages_today), "TODAY", CHAT_BLUE),
    ]
    f_stat = _font(74)
    f_stat_label = _font(26, bold=False)
    for i, (val, lbl, color) in enumerate(stats):
        x1 = 100 + i * (card_w + gap)
        x2 = x1 + card_w
        # карточка
        draw.rounded_rectangle((x1, stats_y, x2, stats_y + 200), radius=24, fill=CARD_BG, outline=(color[0], color[1], color[2], 90), width=2)
        # цветной топ-бар
        draw.rounded_rectangle((x1, stats_y, x2, stats_y + 8), radius=4, fill=color)
        # значение
        vw = _text_w(draw, val, f_stat)
        draw.text((x1 + (card_w - vw) // 2, stats_y + 40), val, font=f_stat, fill=TEXT)
        # лейбл
        lw = _text_w(draw, lbl, f_stat_label)
        draw.text((x1 + (card_w - lw) // 2, stats_y + 145), lbl, font=f_stat_label, fill=color)

    # ── Нижняя CTA-плашка с QR ────────────────────────────────────────────────
    cta_y1, cta_y2 = 1760, 1900
    draw.rounded_rectangle((60, cta_y1, WIDTH - 60, cta_y2), radius=32, fill=CTA_BG)

    # QR слева
    qr_size = 110
    try:
        qr = _make_qr(BOT_URL, size=qr_size)
        # белая подложка с скруглением для QR
        qr_pad = 12
        qx, qy = 90, cta_y1 + (cta_y2 - cta_y1 - qr_size) // 2
        draw.rounded_rectangle((qx - qr_pad, qy - qr_pad, qx + qr_size + qr_pad, qy + qr_size + qr_pad), radius=14, fill=(255, 255, 255))
        img.paste(qr, (qx, qy), qr)
    except Exception:
        qx = 90
        qr_size = 0

    # Текст справа от QR
    text_left = qx + qr_size + 50 if qr_size else 120
    f_cta_top = _font(28, bold=False)
    f_cta_url = _font(46)
    draw.text((text_left, cta_y1 + 30), "LEARN ENGLISH WITH", font=f_cta_top, fill=MUTED)
    draw.text((text_left, cta_y1 + 65), "@engspeech_bot", font=f_cta_url, fill=ACCENT)

    out = img.convert("RGB")
    buf = BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
