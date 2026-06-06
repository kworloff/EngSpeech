"""
EngSpeech — Story Cards
Premium SaaS-grade design system inspired by Linear, Stripe, Notion, ElevenLabs.

Constants are intentionally explicit. One file, no abstractions, no theming layer —
because there are only 5 templates and design tokens never need to change at runtime.
"""

from io import BytesIO
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 1080, 1920

# ── Design tokens ─────────────────────────────────────────────────────────────
BG = (8, 8, 10)
TEXT = (250, 250, 250)
MUTED = (122, 124, 134)
DIM = (66, 67, 73)
DIVIDER = (38, 38, 42)
ACCENT = (0, 229, 153)
ACCENT_GLOW = (0, 229, 153, 55)

PAD_X = 96
BRAND_Y = 120
FOOTER_Y = HEIGHT - 100
QR_SIZE = 160
BOT_URL = "https://t.me/engspeech_bot"

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT_REGULAR
    if not Path(path).exists():
        path = FONT_REGULAR if Path(FONT_REGULAR).exists() else FONT_BOLD
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _measure(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _center(draw, y, text, font, fill):
    w, _ = _measure(draw, text, font)
    draw.text(((WIDTH - w) // 2, y), text, font=font, fill=fill)


def _fit_font(draw, text, max_size: int, max_width: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """Возвращает максимально крупный шрифт при котором text влезает в max_width."""
    size = max_size
    while size > 40:
        f = _font(size, bold=bold)
        w, _ = _measure(draw, text, f)
        if w <= max_width:
            return f
        size -= 8
    return _font(40, bold=bold)


HERO_MAX_W = WIDTH - PAD_X * 2  # = 888px


def _tracked_label(draw, y, text, font, fill, tracking=10):
    """Uppercase + tracked label. Premium SaaS section marker."""
    text = text.upper()
    widths = []
    for ch in text:
        if ch == " ":
            widths.append(int(font.size * 0.4))
        else:
            w, _ = _measure(draw, ch, font)
            widths.append(w)
    total = sum(widths) + tracking * (len(text) - 1)
    x = (WIDTH - total) // 2
    for ch, w in zip(text, widths):
        if ch != " ":
            draw.text((x, y), ch, font=font, fill=fill)
        x += w + tracking


def _glow(img, cx, cy, radius, color, blur=200):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def _hairline(draw, y, width=240, color=DIVIDER):
    x1 = (WIDTH - width) // 2
    draw.rectangle((x1, y, x1 + width, y + 2), fill=color)


def _base():
    img = Image.new("RGB", (WIDTH, HEIGHT), BG).convert("RGBA")
    # ambient glow — единственный декор. По центру, очень мягкий.
    _glow(img, WIDTH // 2, int(HEIGHT * 0.48), 360, ACCENT_GLOW, blur=220)
    return img


def _brand(img, draw):
    logo_path = Path(__file__).parent.parent / "assets" / "logo_icon.png"
    text_x = PAD_X
    if logo_path.exists():
        try:
            logo = Image.open(logo_path).convert("RGBA")
            h = 72  # крупнее, чтобы пропорция не обрезалась
            ratio = h / logo.height
            logo = logo.resize((int(logo.width * ratio), h), Image.LANCZOS)
            img.paste(logo, (PAD_X, BRAND_Y), logo)
            text_x = PAD_X + logo.width + 22
        except Exception:
            pass
    f = _font(38)
    # выравниваем текст по вертикальному центру логотипа
    draw.text((text_x, BRAND_Y + 18), "EngSpeech", font=f, fill=TEXT)


def _make_qr(url: str, size: int = QR_SIZE) -> Image.Image:
    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color=(20, 22, 32), back_color="white").convert("RGBA")
    return img.resize((size, size), Image.LANCZOS)


def _footer(img, draw, handle: str = "@engspeech_bot"):
    """QR + handle, центрированный композит."""
    qr = _make_qr(BOT_URL, size=QR_SIZE)
    pad = 12  # белая подложка вокруг QR для красоты и сканируемости
    plate_size = QR_SIZE + pad * 2

    f = _font(30, bold=False)
    text_w, text_h = _measure(draw, handle, f)

    gap = 24
    total_w = plate_size + gap + text_w
    start_x = (WIDTH - total_w) // 2
    base_y = FOOTER_Y - plate_size  # opцентровка по нижнему отступу

    # подложка под QR со скруглениями
    draw.rounded_rectangle(
        (start_x, base_y, start_x + plate_size, base_y + plate_size),
        radius=18, fill=(255, 255, 255),
    )
    img.paste(qr, (start_x + pad, base_y + pad), qr)

    # handle справа от QR, по вертикальному центру
    text_x = start_x + plate_size + gap
    text_y = base_y + (plate_size - text_h) // 2 - 4
    draw.text((text_x, text_y), handle, font=f, fill=TEXT)


def _to_png(img):
    buf = BytesIO()
    img.convert("RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ── Template 1 — English Level ────────────────────────────────────────────────

def render_level(level: str, description: str, percent_to_next: int, next_level: str | None) -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 720, "Your English Level", _font(28), MUTED, tracking=12)

    # Hero — массивная буква
    f_hero = _font(380)
    _center(draw, 780, level, f_hero, TEXT)

    # Description
    _center(draw, 1280, description, _font(56), TEXT)

    _hairline(draw, 1400)

    # Caption
    caption = f"{percent_to_next}% to {next_level}" if next_level else "Max level reached"
    _center(draw, 1440, caption, _font(38, bold=False), MUTED)

    _footer(img, draw)
    return _to_png(img)


# ── Template 2 — Daily Progress ───────────────────────────────────────────────

def render_today(minutes: int, mistakes: int) -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 720, "Today", _font(28), MUTED, tracking=12)

    hero = f"{minutes} min"
    f_hero = _fit_font(draw, hero, 340, HERO_MAX_W)
    _center(draw, 800, hero, f_hero, TEXT)

    _center(draw, 1260, "spoken in English", _font(56), TEXT)

    _hairline(draw, 1380)

    _center(draw, 1420, f"{mistakes} mistakes corrected", _font(38, bold=False), MUTED)

    _footer(img, draw)
    return _to_png(img)


# ── Template 3 — Monthly Growth ───────────────────────────────────────────────

def render_growth(period: str, from_level: str, to_level: str, percent: int, metric: str) -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 720, f"{period} Progress", _font(28), MUTED, tracking=12)

    # Hero: B1 → B2, со стрелкой акцентом (единственный цветной элемент)
    # Подбираем размер чтобы вся композиция влезла
    gap = 40
    hero_size = 300
    arrow_size = 220
    while hero_size > 100:
        f_hero = _font(hero_size)
        f_arrow = _font(arrow_size)
        fw, _ = _measure(draw, from_level, f_hero)
        aw, _ = _measure(draw, "→", f_arrow)
        tw, _ = _measure(draw, to_level, f_hero)
        total = fw + gap + aw + gap + tw
        if total <= HERO_MAX_W:
            break
        hero_size -= 16
        arrow_size = int(hero_size * 0.73)
    x = (WIDTH - total) // 2
    hero_y = 820

    draw.text((x, hero_y), from_level, font=f_hero, fill=TEXT)
    x += fw + gap
    # стрелка чуть ниже визуально из-за asymmetric bbox в Pillow
    draw.text((x, hero_y + 36), "→", font=f_arrow, fill=ACCENT)
    x += aw + gap
    draw.text((x, hero_y), to_level, font=f_hero, fill=TEXT)

    # Secondary stat — большая цифра %
    f_pct = _font(120)
    pct_text = f"+{percent}%"
    _center(draw, 1280, pct_text, f_pct, TEXT)

    _center(draw, 1440, metric, _font(40, bold=False), MUTED)

    _footer(img, draw)
    return _to_png(img)


# ── Template 4 — Pronunciation Score ──────────────────────────────────────────

def render_pronunciation(score: int, top_percent: int, encouragement: str = "Keep going") -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 720, "Pronunciation", _font(28), MUTED, tracking=12)

    f_hero = _font(380)
    _center(draw, 780, f"{score}%", f_hero, TEXT)

    _hairline(draw, 1310)

    _center(draw, 1350, f"Top {top_percent}%", _font(58), TEXT)
    _center(draw, 1440, encouragement, _font(38, bold=False), MUTED)

    _footer(img, draw)
    return _to_png(img)


# ── Template 5 — Voice Streak ─────────────────────────────────────────────────

def render_streak(days: int) -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 720, "Voice Streak", _font(28), MUTED, tracking=12)

    # Hero composite: число гигантское + "days" поменьше
    num = str(days)
    unit = "days"
    gap = 28
    num_size = 380
    while num_size > 120:
        f_num = _font(num_size)
        f_unit = _font(int(num_size * 0.32))
        nw, nh = _measure(draw, num, f_num)
        uw, uh = _measure(draw, unit, f_unit)
        total = nw + gap + uw
        if total <= HERO_MAX_W:
            break
        num_size -= 20
    x = (WIDTH - total) // 2
    hero_y = 800

    draw.text((x, hero_y), num, font=f_num, fill=TEXT)
    # юнит выравниваем по baseline (визуально снизу)
    draw.text((x + nw + gap, hero_y + nh - uh - 30), unit, font=f_unit, fill=MUTED)

    _hairline(draw, 1340)

    _center(draw, 1380, "You spoke English", _font(46), TEXT)
    _center(draw, 1440, "every day", _font(46), TEXT)

    _footer(img, draw)
    return _to_png(img)


# ── Template 6 — Shadowing Score ─────────────────────────────────────────────

def render_shadowing(score: int, sessions: int, best: int) -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 720, "Shadowing", _font(28), MUTED, tracking=12)

    f_hero = _font(340)
    _center(draw, 790, f"{score}%", f_hero, TEXT)

    _hairline(draw, 1310)

    _center(draw, 1360, f"{sessions} sessions  ·  best {best}%", _font(42), MUTED)
    encouragement = "Keep repeating!" if score < 80 else "Sounding native!"
    _center(draw, 1430, encouragement, _font(38, bold=False), MUTED)

    _footer(img, draw)
    return _to_png(img)


def render_interview(track_name: str, score: int, grammar: int, fluency: int, star: int) -> bytes:
    img = _base()
    draw = ImageDraw.Draw(img)
    _brand(img, draw)

    _tracked_label(draw, 620, "Mock Interview", _font(28), MUTED, tracking=12)
    _tracked_label(draw, 670, track_name.upper(), _font(24), ACCENT, tracking=14)

    f_hero = _fit_font(draw, f"{score}", 300, HERO_MAX_W)
    _center(draw, 730, str(score), f_hero, TEXT)
    _center(draw, 1080, "/ 100", _font(56, bold=False), MUTED)

    _hairline(draw, 1200)

    metrics = f"Grammar {grammar}  ·  Fluency {fluency}  ·  STAR {star}"
    _center(draw, 1260, metrics, _font(38, bold=False), MUTED)

    tag = "Interview Ready!" if score >= 75 else ("Good Progress!" if score >= 55 else "Keep Practicing!")
    _center(draw, 1340, tag, _font(44), ACCENT)

    _footer(img, draw)
    return _to_png(img)
