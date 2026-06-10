"""
EngSpeech TikTok video generator — AI-only, animated.

Usage:
    python tiktok/generate.py --topic "EMBARRASSED vs PREGNANT"
    python tiktok/generate.py --count 5
    python tiktok/generate.py --topics "silent letters,make vs do,rizz"

Output: tiktok/video/<slug>/video.mp4 + caption.txt
"""

import argparse
import asyncio
import json
import os
import random
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    from pilmoji import Pilmoji
    _HAS_PILMOJI = True
except ImportError:
    _HAS_PILMOJI = False

ROOT      = Path(__file__).parent.parent
OUT_DIR   = Path(__file__).parent / "video"
MUSIC_DIR = Path(__file__).parent / "music"
OUT_DIR.mkdir(exist_ok=True)
MUSIC_DIR.mkdir(exist_ok=True)

# ── Canvas ─────────────────────────────────────────────────────────────────────
W, H = 1080, 1920
FPS  = 60          # 60 fps — TikTok's re-encoder preserves more detail on high-fps inputs

# Frame-count helpers — defined in seconds so they auto-scale with FPS
def _f(seconds: float) -> int:
    return max(1, int(round(seconds * FPS)))

# ── Palette ────────────────────────────────────────────────────────────────────
WHITE       = (255, 255, 255)
MUTED       = (160, 168, 210)
GREEN       = (  0, 218, 128)
RED         = (255,  75,  75)
YELLOW      = (255, 215,  55)
BLUE        = ( 88, 172, 255)
ORANGE      = (255, 145,  55)
PURPLE      = (188, 110, 255)
BRAND_LIGHT = (138, 148, 255)
BRAND       = ( 91,  91, 214)
BRAND_DARK  = ( 52,  48, 168)
BG_TOP      = (  8,   8,  28)
BG_BOTTOM   = ( 18,  14,  62)

COLOR_MAP = {
    "WHITE": WHITE, "GREEN": GREEN, "RED": RED, "YELLOW": YELLOW,
    "BLUE": BLUE, "PURPLE": PURPLE, "ORANGE": ORANGE, "MUTED": MUTED,
}

# ── Safe zones ─────────────────────────────────────────────────────────────────
BADGE_Y     = 268
CONTENT_TOP = 400
CONTENT_BOT = 1340
FOOTER_Y    = 1400
CONTENT_W   = W - 100

# ── Fonts ──────────────────────────────────────────────────────────────────────
_HOME = Path.home()
_FONT_BOLD = [
    str(_HOME / "Library/Fonts/JetBrainsMonoNerdFont-ExtraBold.ttf"),
    str(_HOME / "Library/Fonts/JetBrainsMonoNerdFont-Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
_FONT_REG = [
    str(_HOME / "Library/Fonts/JetBrainsMonoNerdFont-Medium.ttf"),
    str(_HOME / "Library/Fonts/JetBrainsMonoNerdFont-Regular.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]

def _fnt(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = _FONT_BOLD if bold else _FONT_REG
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    raise RuntimeError(f"No usable font found. Install JetBrains Mono or DejaVu.")


# Font with broader unicode coverage (IPA, special symbols) — used for IPA transcriptions
_FONT_UNICODE = [
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    str(_HOME / "Library/Fonts/DejaVuSans.ttf"),
    "/System/Library/Fonts/Helvetica.ttc",
]

def _fnt_ipa(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_UNICODE:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Fallback to monospace if nothing better available
    return _fnt(size)


def _fit_font(text: str, max_w: int, max_size: int, min_size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """Возвращает самый крупный шрифт от max_size до min_size, при котором text помещается в max_w."""
    size = max_size
    while size > min_size:
        f = _fnt(size, bold)
        if f.getbbox(text)[2] <= max_w:
            return f
        size -= 4
    return _fnt(min_size, bold)


# ── Data model ─────────────────────────────────────────────────────────────────

@dataclass
class Line:
    text:  str
    color: tuple = field(default_factory=lambda: WHITE)
    size:  int   = 52
    bold:  bool  = False


@dataclass
class Slide:
    lines:       list  = field(default_factory=list)
    duration:    float = 2.8
    # Split-screen mode (used when post.format == "split"):
    is_split:    bool  = False
    left_title:  str   = ""
    right_title: str   = ""
    left_lines:  list  = field(default_factory=list)   # list of Line
    right_lines: list  = field(default_factory=list)
    # Free-form sub-format payload for non-standard formats
    # kind ∈ "" | "quiz_question" | "quiz_timer" | "quiz_reveal" | "dict" | "pov"
    kind:        str   = ""
    data:        dict  = field(default_factory=dict)


@dataclass
class Post:
    tag:       str
    tag_color: tuple
    slides:    list
    tts:       str
    slug:      str  = "post"
    caption:   str  = ""
    hashtags:  str  = ""
    format:    str  = "standard"   # "standard"|"split"|"hot_take"|"quiz"|"dict"|"pov"


def _T(t, c=WHITE):  return Line(t, c, 108, bold=True)
def _B(t, c=WHITE):  return Line(t, c,  82, bold=True)
def _M(t, c=WHITE):  return Line(t, c,  56)
def _S(t, c=MUTED):  return Line(t, c,  42)
def _G():             return Line("",  WHITE, 48)


# ── Layout ─────────────────────────────────────────────────────────────────────

def _wrap(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if font.getbbox(test)[2] > max_w and cur:
            lines.append(cur); cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines or [""]


def _layout(slide_lines: list, max_w: int) -> list[tuple]:
    result = []
    for ln in slide_lines:
        if not ln.text:
            result.append((ln, [], ln.size + 10))
            continue
        f  = _fnt(ln.size, ln.bold)
        bb = f.getbbox("Ag")
        lh = bb[3] - bb[1] + 22
        result.append((ln, _wrap(ln.text, f, max_w), lh))
    return result


# ── Easing ─────────────────────────────────────────────────────────────────────

def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3

def _ease_out_back(t: float, overshoot: float = 1.4) -> float:
    t = max(0.0, min(1.0, t))
    c3 = overshoot + 1
    c1 = overshoot
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ── Particles ──────────────────────────────────────────────────────────────────

_PARTICLE_COLORS = [BRAND_LIGHT, BRAND, (200, 210, 255), (100, 80, 220)]

def _make_particles(seed: int = 0, n: int = 22) -> list[dict]:
    rng = np.random.RandomState(seed)
    return [
        {
            "x":     float(rng.randint(0, W)),
            "y":     float(rng.randint(0, H)),
            "vy":    rng.uniform(0.4, 1.5),
            "vx":    rng.uniform(-0.3, 0.3),
            "r":     rng.randint(2, 7),
            "alpha": rng.uniform(0.15, 0.55),
            "color": _PARTICLE_COLORS[rng.randint(0, len(_PARTICLE_COLORS))],
        }
        for _ in range(n)
    ]


def _render_particles(arr: np.ndarray, particles: list[dict], frame: int) -> np.ndarray:
    img  = Image.fromarray(arr)
    draw = ImageDraw.Draw(img, "RGBA")
    for p in particles:
        x = p["x"] + p["vx"] * frame
        y = (p["y"] - p["vy"] * frame) % H
        r = p["r"]
        a = int(p["alpha"] * 255)
        c = (*p["color"], a)
        draw.ellipse([x - r, y - r, x + r, y + r], fill=c)
    return np.array(img.convert("RGB"))


# ── Grain ──────────────────────────────────────────────────────────────────────

def _add_grain(arr: np.ndarray, frame: int, strength: float = 6.0) -> np.ndarray:
    rng   = np.random.RandomState(frame % 120)
    noise = rng.randint(-int(strength), int(strength) + 1, (H, W), dtype=np.int16)
    arr   = arr.astype(np.int16)
    for c in range(3):
        arr[:, :, c] += noise
    return np.clip(arr, 0, 255).astype(np.uint8)


# ── Glow text ──────────────────────────────────────────────────────────────────

def _glow_text(base: Image.Image, x: int, y: int, text: str,
               font: ImageFont.FreeTypeFont, color: tuple,
               radius: int = 18, strength: float = 0.6) -> None:
    """Render glowing text — blurred halo + sharp text on top."""
    # Get tight bbox for the text
    bb   = font.getbbox(text)
    pw   = bb[2] - bb[0] + radius * 4
    ph   = bb[3] - bb[1] + radius * 4
    pad  = radius * 2

    glow = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    gd   = ImageDraw.Draw(glow)
    gd.text((pad - bb[0], pad - bb[1]), text, font=font,
            fill=(*color, int(200 * strength)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius))

    # Paste glow onto base (centered on x, y with anchor mm)
    gx = x - pw // 2
    gy = y - ph // 2
    base.paste(glow, (gx, gy), mask=glow)

    # Sharp text on top
    draw = ImageDraw.Draw(base)
    draw.text((x, y), text, font=font, fill=color, anchor="mm")


# ── Background ─────────────────────────────────────────────────────────────────

_BG_CACHE: np.ndarray | None = None


def _make_bg_static() -> np.ndarray:
    """Static gradient + vignette. Cached after first computation."""
    global _BG_CACHE
    if _BG_CACHE is not None:
        return _BG_CACHE.copy()
    t   = np.linspace(0, 1, H)
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for c in range(3):
        col = (BG_TOP[c] * (1 - t) + BG_BOTTOM[c] * t).astype(np.uint8)
        arr[:, :, c] = col[:, None]
    cx, cy = W / 2, H / 2
    ys = np.arange(H)[:, None]; xs = np.arange(W)[None, :]
    dist    = np.sqrt(((xs - cx) / W) ** 2 + ((ys - cy) / H) ** 2)
    vignette = np.clip(1 - dist * 1.3, 0.30, 1.0)[:, :, None]
    arr = np.clip(arr * vignette, 0, 255).astype(np.uint8)
    _BG_CACHE = arr
    return arr.copy()


def _make_bg() -> np.ndarray:
    return _make_bg_static()


def _add_light_sweep(arr: np.ndarray, frame: int, slide_idx: int, total_frames: int) -> np.ndarray:
    """
    Adds a diagonal light ray that drifts across the screen — gives a 'cinematic'
    moving-light feel. Travels once per slide, fades in/out softly.
    """
    # progress in [0..1] across this slide
    t = (frame % max(total_frames, 1)) / max(total_frames, 1)
    # Smooth fade in then fade out
    intensity = np.sin(np.pi * t) * 0.55  # peaks at t=0.5
    if intensity < 0.05:
        return arr

    # Diagonal band — angle ~22°, width 380 px, center moves left→right
    cx = -300 + (W + 600) * t
    ys = np.arange(H)[:, None].astype(np.float32)
    xs = np.arange(W)[None, :].astype(np.float32)
    # Distance from diagonal line (angle 22° = slope ~0.4)
    band_dist = np.abs((xs - cx) - 0.4 * (ys - H / 2))
    band = np.clip(1.0 - band_dist / 190.0, 0.0, 1.0)
    band = band ** 2  # softer falloff
    add = (band[:, :, None] * intensity * np.array([60, 70, 130], dtype=np.float32)).astype(np.int16)
    out = arr.astype(np.int16) + add
    return np.clip(out, 0, 255).astype(np.uint8)


# ── Badge ──────────────────────────────────────────────────────────────────────

import re as _re_emoji
_EMOJI_RE = _re_emoji.compile(
    r'[\U00010000-\U0010ffff\U00002600-\U000027BF\U0001F300-\U0001FAFF]'
)


def _has_emoji(s: str) -> bool:
    return bool(_EMOJI_RE.search(s))


def _measure_text(font: ImageFont.FreeTypeFont, text: str, emoji_scale: float = 1.0) -> int:
    """Width estimate that accounts for emoji rendered as ~1em squares by pilmoji."""
    if not _has_emoji(text):
        return font.getbbox(text)[2]
    width = 0
    for ch in text:
        if _EMOJI_RE.match(ch):
            width += int(font.size * emoji_scale)
        else:
            width += font.getbbox(ch)[2]
    return width


def _draw_text_with_emoji(img: Image.Image, x: int, y: int, text: str,
                          font: ImageFont.FreeTypeFont, color: tuple, anchor: str = "mm") -> None:
    """Draws text. Uses pilmoji for emoji support if available + network ok,
    else strips emoji and draws clean."""
    def _draw_clean():
        clean = _EMOJI_RE.sub('', text).strip()
        if clean:
            ImageDraw.Draw(img).text((x, y), clean, font=font, fill=color, anchor=anchor)

    if not _has_emoji(text):
        ImageDraw.Draw(img).text((x, y), text, font=font, fill=color, anchor=anchor)
        return

    if not _HAS_PILMOJI:
        _draw_clean()
        return

    # pilmoji uses top-left anchor — compute offset to emulate "mm"
    width  = _measure_text(font, text)
    height = font.size
    if anchor == "mm":
        tx = x - width // 2
        ty = y - height // 2
    elif anchor == "lm":
        tx = x
        ty = y - height // 2
    else:
        tx, ty = x, y

    try:
        with Pilmoji(img) as pm:
            pm.text((tx, ty), text, font=font, fill=color, emoji_scale_factor=1.0)
    except Exception:
        # Network down / CDN error — strip emoji and draw clean
        _draw_clean()


def _draw_badge(img: Image.Image, post: Post, frame: int, total_frames: int) -> None:
    draw   = ImageDraw.Draw(img)
    tf     = _fnt(40, bold=True)
    tw     = _measure_text(tf, post.tag) + 68
    th     = 72
    tx     = (W - tw) // 2
    ty     = BADGE_Y

    # Subtle pulse on glow
    pulse  = 0.5 + 0.5 * np.sin(frame / total_frames * np.pi * 4)
    glow_r = int(8 + pulse * 6)

    # Outer glow
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd   = ImageDraw.Draw(glow)
    gd.rounded_rectangle([tx - glow_r, ty - glow_r,
                          tx + tw + glow_r, ty + th + glow_r],
                         radius=40, fill=(*BRAND, int(40 + pulse * 30)))
    glow = glow.filter(ImageFilter.GaussianBlur(glow_r + 4))
    img.paste(glow, mask=glow)

    draw.rounded_rectangle([tx - 4, ty - 4, tx + tw + 4, ty + th + 4],
                           radius=40, fill=BRAND_DARK)
    draw.rounded_rectangle([tx, ty, tx + tw, ty + th],
                           radius=36, fill=(16, 16, 50))
    draw.rounded_rectangle([tx + 2, ty + 2, tx + tw - 2, ty + th - 2],
                           radius=34, outline=BRAND_LIGHT, width=2)

    if _has_emoji(post.tag):
        # Pilmoji path — no glow, just clean text with color emoji
        _draw_text_with_emoji(img, W // 2, ty + th // 2, post.tag,
                              tf, post.tag_color, anchor="mm")
    else:
        _glow_text(img, W // 2, ty + th // 2, post.tag, tf, post.tag_color,
                   radius=10, strength=0.7)

    draw = ImageDraw.Draw(img)
    draw.line([(W // 2 - 60, ty + th + 20), (W // 2 + 60, ty + th + 20)],
              fill=BRAND, width=3)


# ── Progress dots ──────────────────────────────────────────────────────────────

def _draw_progress(draw: ImageDraw.ImageDraw, current: int, total: int) -> None:
    dot_r  = 6
    gap    = 22
    width  = total * (dot_r * 2) + (total - 1) * gap
    sx     = (W - width) // 2
    y      = BADGE_Y - 36
    for i in range(total):
        x   = sx + i * (dot_r * 2 + gap) + dot_r
        col = BRAND_LIGHT if i == current else (50, 50, 90)
        draw.ellipse([x - dot_r, y - dot_r, x + dot_r, y + dot_r], fill=col)


# ── Footer ─────────────────────────────────────────────────────────────────────

def _draw_footer(img: Image.Image) -> None:
    draw = ImageDraw.Draw(img)
    draw.line([(W // 2 - 80, FOOTER_Y - 44), (W // 2 + 80, FOOTER_Y - 44)],
              fill=BRAND, width=2)
    _glow_text(img, W // 2, FOOTER_Y, "@engspeechtg",
               _fnt(54, bold=True), BRAND_LIGHT, radius=12, strength=0.5)
    draw = ImageDraw.Draw(img)
    draw.text((W // 2, FOOTER_Y + 68), "новые слова каждый день",
              font=_fnt(36), fill=MUTED, anchor="mm")


# ── Split-screen renderer ─────────────────────────────────────────────────────

def _render_split_content(img: Image.Image, slide,
                          frame: int, total_frames: int, exit_alpha: int) -> Image.Image:
    """Render two columns separated by a divider. Used when slide.is_split."""
    draw = ImageDraw.Draw(img)

    enter_frames = int(total_frames * 0.30)
    LINE_STAGGER = _f(0.30)   # ~9 @ 30fps, ~18 @ 60fps
    LINE_ENTER   = _f(0.53)   # ~16 @ 30fps, ~32 @ 60fps

    # Divider line (animated reveal)
    cx = W // 2
    div_top = CONTENT_TOP + 20
    div_bot = CONTENT_BOT - 20
    div_prog = _ease_out_cubic(min(1.0, frame / max(int(total_frames * 0.15), 1)))
    div_end_y = int(div_top + (div_bot - div_top) * div_prog)
    div_alpha = int(120 * exit_alpha / 255)
    draw.line([(cx, div_top), (cx, div_end_y)], fill=(*BRAND_LIGHT, div_alpha), width=3)

    half_w = (W - 140) // 2  # 70px margin from edges + 70px from divider each side
    left_x_center  = (W // 2 - half_w // 2) - 15
    right_x_center = (W // 2 + half_w // 2) + 15

    def _render_col(title: str, lines: list, x_center: int, col_idx: int, color_tint: tuple) -> None:
        """Render one column: title (top) + stacked lines below."""
        nonlocal img, draw

        title_y = CONTENT_TOP + 80

        # Title (small, branded color)
        if title:
            t_prog = _ease_out_cubic(min(1.0, (frame - col_idx * 5) / 14)) if frame >= col_idx * 5 else 0
            if t_prog > 0:
                t_alpha = int(t_prog * exit_alpha)
                f_title = _fnt(44, bold=True)
                draw.text(
                    (x_center, title_y),
                    title.upper(),
                    font=f_title,
                    fill=(*color_tint, t_alpha),
                    anchor="mm",
                )
                # Underline accent
                tw = f_title.getbbox(title.upper())[2]
                draw.line(
                    [(x_center - tw // 2, title_y + 36), (x_center + tw // 2, title_y + 36)],
                    fill=(*color_tint, int(180 * exit_alpha / 255)),
                    width=3,
                )

        # Lines stacked under title
        if not lines:
            return

        # Layout lines for this column with reduced width
        layout = _layout(lines, half_w)
        total_h = sum(lh * max(len(ws), 1) for _, ws, lh in layout)
        # Center vertically in space below title
        zone_top = title_y + 90
        zone_bot = CONTENT_BOT - 40
        base_y   = zone_top + ((zone_bot - zone_top) - total_h) // 2

        y = base_y
        # Start staggering after title
        start_offset = 18 + col_idx * 4
        for line_i, (ln, wrapped, lh) in enumerate(layout):
            if not wrapped:
                y += lh
                continue
            line_start = start_offset + line_i * LINE_STAGGER
            line_prog = (frame - line_start) / LINE_ENTER if frame >= line_start else 0
            line_prog = max(0.0, min(1.0, line_prog))
            if line_prog <= 0:
                y += lh * len(wrapped)
                continue

            if ln.bold and ln.size >= 70:
                enter_t = _ease_out_back(line_prog, overshoot=1.2)
            else:
                enter_t = _ease_out_cubic(line_prog)

            alpha = int(enter_t * exit_alpha)
            slide_off = int((1 - _ease_out_cubic(line_prog)) * 50)

            if frame > enter_frames:
                breathe_t = (frame - enter_frames) / max(total_frames - enter_frames, 1)
                breathe_off = int(np.sin(breathe_t * np.pi * 3 + line_i + col_idx) * 3)
            else:
                breathe_off = 0

            f = _fnt(ln.size, ln.bold)
            for wl in wrapped:
                draw_y = y + lh // 2 + slide_off + breathe_off
                needs_glow = ln.color not in (WHITE, MUTED)
                if needs_glow and alpha > 40:
                    layer = img.copy()
                    _glow_text(layer, x_center, draw_y, wl, f, ln.color, radius=12, strength=0.5)
                    img = Image.blend(img, layer, alpha / 255)
                    draw = ImageDraw.Draw(img)
                else:
                    rgba_col = (*ln.color, alpha)
                    draw.text((x_center, draw_y), wl, font=f, fill=rgba_col, anchor="mm")
                y += lh

    # Left column: blue tint
    _render_col(slide.left_title, slide.left_lines, left_x_center, 0, BLUE)
    # Right column: green tint
    _render_col(slide.right_title, slide.right_lines, right_x_center, 1, GREEN)

    return img


# ── Cinematic transitions ─────────────────────────────────────────────────────

def _apply_zoom_blur(img: Image.Image, scale: float, blur: float) -> Image.Image:
    """Apply uniform scale and gaussian blur to the whole image."""
    if abs(scale - 1.0) < 0.005 and blur < 0.2:
        return img
    if blur > 0.2:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if abs(scale - 1.0) >= 0.005:
        new_w, new_h = int(W * scale), int(H * scale)
        scaled = img.resize((new_w, new_h), Image.LANCZOS)
        # Center crop / pad to W×H
        if scale > 1.0:
            ox, oy = (new_w - W) // 2, (new_h - H) // 2
            img = scaled.crop((ox, oy, ox + W, oy + H))
        else:
            canvas = Image.new("RGB", (W, H), (0, 0, 0))
            ox, oy = (W - new_w) // 2, (H - new_h) // 2
            canvas.paste(scaled, (ox, oy))
            img = canvas
    return img


def _render_insert_frame(post: Post, label: str, color: tuple,
                         particles: list[dict], frame: int, total: int) -> np.ndarray:
    """
    A short attention-grab frame between slides. Big single word/symbol
    centered, with scale-pop + glow burst + flash background.
    `total` = frames in this insert (e.g. 12 = 0.4 sec @ 30fps).
    """
    arr = _make_bg()
    arr = _add_light_sweep(arr, frame, 99, total)
    # Brief BG flash (first half)
    t = frame / max(total - 1, 1)
    if t < 0.45:
        flash = (1 - t / 0.45) * 0.65
        flash_layer = np.array([color[0], color[1], color[2]], dtype=np.float32)
        arr = np.clip(
            arr.astype(np.float32) * (1 - flash * 0.3) + flash_layer * flash * 0.45,
            0, 255,
        ).astype(np.uint8)
    arr = _render_particles(arr, particles, frame + 17000)
    arr = _add_grain(arr, frame + 17000)

    img = Image.fromarray(arr)

    # Scale-pop label
    pop = _ease_out_back(min(1.0, frame / max(total * 0.45, 1)), overshoot=1.6)
    out_t = max(0.0, (frame - total * 0.65) / max(total * 0.35, 1))
    out_t = _ease_in_out(min(1.0, out_t))
    scale = 0.6 + 0.45 * pop - 0.18 * out_t
    alpha = int(255 * (1.0 - out_t))

    size  = int(180 * scale)
    f     = _fnt(max(80, size), bold=True)
    cx, cy = W // 2, H // 2

    # Big halo behind
    halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    hd   = ImageDraw.Draw(halo)
    halo_r = int(220 + 80 * pop)
    hd.ellipse(
        [cx - halo_r, cy - halo_r, cx + halo_r, cy + halo_r],
        fill=(*color, int(110 * pop * (1 - out_t))),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(halo_r // 3))
    img.paste(halo, mask=halo)

    if _has_emoji(label):
        _draw_text_with_emoji(img, cx, cy, label, f, color)
    else:
        _glow_text(img, cx, cy, label, f, color, radius=20, strength=0.85)

    # Badge + footer stay
    _draw_badge(img, post, frame, total)
    _draw_footer(img)

    return np.array(img)


def _hero_bloom(img: Image.Image, x: int, y: int, radius_px: int,
                color: tuple, strength: float) -> Image.Image:
    """A radial bloom — expanding white-ish halo around a hero word."""
    if strength <= 0:
        return img
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld    = ImageDraw.Draw(layer)
    alpha = int(170 * strength)
    ld.ellipse(
        [x - radius_px, y - radius_px, x + radius_px, y + radius_px],
        fill=(*color, alpha),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(radius_px // 2))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


# ── Alternate backgrounds (for new formats) ───────────────────────────────────

_PAPER_CACHE: np.ndarray | None = None

def _make_bg_paper() -> np.ndarray:
    """Cream paper background for dict-style cards. Subtle warm vignette, no glow."""
    global _PAPER_CACHE
    if _PAPER_CACHE is not None:
        return _PAPER_CACHE.copy()
    base = np.array([248, 244, 232], dtype=np.uint8)
    arr = np.tile(base, (H, W, 1)).reshape(H, W, 3).astype(np.uint8)
    # very subtle warm vignette
    cx, cy = W / 2, H / 2
    ys = np.arange(H)[:, None]; xs = np.arange(W)[None, :]
    d = np.sqrt(((xs - cx) / W) ** 2 + ((ys - cy) / H) ** 2)
    v = np.clip(1 - d * 0.35, 0.85, 1.0)[:, :, None]
    arr = np.clip(arr * v, 0, 255).astype(np.uint8)
    _PAPER_CACHE = arr
    return arr.copy()


_POV_CACHE: np.ndarray | None = None

def _make_bg_cinema() -> np.ndarray:
    """Cinematic dark background with letterbox bars baked in."""
    global _POV_CACHE
    if _POV_CACHE is not None:
        return _POV_CACHE.copy()
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    # deep slate gradient
    t = np.linspace(0, 1, H)
    top = np.array([14, 14, 22], dtype=np.float32)
    bot = np.array([22, 18, 38], dtype=np.float32)
    for c in range(3):
        col = (top[c] * (1 - t) + bot[c] * t)
        arr[:, :, c] = col[:, None]
    cx, cy = W / 2, H / 2
    ys = np.arange(H)[:, None]; xs = np.arange(W)[None, :]
    d = np.sqrt(((xs - cx) / W) ** 2 + ((ys - cy) / H) ** 2)
    v = np.clip(1 - d * 1.0, 0.20, 1.0)[:, :, None]
    arr = np.clip(arr * v, 0, 255).astype(np.uint8)
    # Letterbox black bars (cinematic 2.35:1 feel inside 9:16)
    arr[:240, :, :] = 0
    arr[-240:, :, :] = 0
    _POV_CACHE = arr
    return arr.copy()


# ── Chat / iMessage helpers ──── (reserved for future formats) ────────────────


# ── Quiz renderer ─────────────────────────────────────────────────────────────

def _quiz_option_card(img: Image.Image, x: int, y: int, w: int, h: int,
                      letter: str, text: str,
                      state: str = "idle",         # "idle" | "correct" | "wrong"
                      alpha: int = 255) -> Image.Image:
    """Draw one A/B/C option as a rounded card. Composites only the card region (fast)."""
    if state == "correct":
        fill   = (24, 70, 44, int(220 * alpha / 255))
        border = (*GREEN, alpha)
        accent = GREEN
    elif state == "wrong":
        fill   = (70, 22, 28, int(160 * alpha / 255))
        border = (*RED, int(180 * alpha / 255))
        accent = RED
    else:
        fill   = (28, 26, 70, int(210 * alpha / 255))
        border = (*BRAND_LIGHT, int(180 * alpha / 255))
        accent = BRAND_LIGHT

    # Build a small RGBA overlay only the size of the card region — avoids
    # alpha-compositing the full 1080×1920 canvas per card.
    pad = 8
    ow, oh = w + pad * 2, h + pad * 2
    overlay = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([pad, pad, pad + w, pad + h], radius=28, fill=fill,
                         outline=border, width=4)

    chip_r = h // 2 - 14
    cx_local = pad + 30 + chip_r
    cy_local = pad + h // 2
    od.ellipse([cx_local - chip_r, cy_local - chip_r,
                cx_local + chip_r, cy_local + chip_r],
               fill=(*accent, int(230 * alpha / 255)))

    img.paste(overlay, (x - pad, y - pad), overlay)
    draw = ImageDraw.Draw(img)
    cx = x + 30 + chip_r
    cy = y + h // 2
    f_letter = _fnt(56, bold=True)
    draw.text((cx, cy), letter, font=f_letter, fill=(WHITE if state != "idle" else (10, 10, 30)), anchor="mm")

    # Option text
    f_text = _fnt(48, bold=True)
    tx = x + 30 + chip_r * 2 + 36
    # wrap if needed
    max_text_w = w - (tx - x) - 60
    lines = _wrap(text, f_text, max_text_w)
    line_h = f_text.getbbox("Ag")[3] + 12
    total_h = line_h * len(lines)
    ty = y + h // 2 - total_h // 2 + line_h // 2 - 4
    for ln_text in lines:
        draw.text((tx, ty), ln_text, font=f_text, fill=WHITE, anchor="lm")
        ty += line_h

    if state == "correct":
        # checkmark on the right
        rx = x + w - 60
        ry = y + h // 2
        draw.text((rx, ry), "✓", font=_fnt(72, bold=True), fill=GREEN, anchor="mm")
    elif state == "wrong":
        rx = x + w - 60
        ry = y + h // 2
        draw.text((rx, ry), "✕", font=_fnt(64, bold=True), fill=RED, anchor="mm")

    return img


def _render_quiz_slide(post: Post, slide, particles, slide_idx, frame, total_frames):
    arr = _make_bg()
    arr = _add_light_sweep(arr, frame, slide_idx, total_frames)
    arr = _render_particles(arr, particles, frame + slide_idx * 300)
    arr = _add_grain(arr, frame + slide_idx * 300)
    img = Image.fromarray(arr)

    enter_frames = int(total_frames * 0.30)
    exit_frames  = int(total_frames * 0.12)
    exit_start   = total_frames - exit_frames
    if frame >= exit_start:
        exit_t = (frame - exit_start) / max(exit_frames, 1)
        exit_alpha = int((1 - _ease_in_out(exit_t)) * 255)
    else:
        exit_alpha = 255

    data = slide.data or {}

    if slide.kind == "quiz_cta":
        n_total = int(data.get("count", 0) or 0)
        # Big headline
        head_y = 600
        hp = _ease_out_back(min(1.0, frame / max(_f(0.30), 1)), overshoot=1.3)
        if hp > 0:
            ha = int(min(1.0, frame / max(_f(0.25), 1)) * exit_alpha)
            hf = _fnt(108, bold=True)
            for i, ln in enumerate(["СКОЛЬКО", "УГАДАЛ?"]):
                _glow_text(img, W // 2, head_y + i * 130, ln, hf, YELLOW,
                           radius=18, strength=0.8)
        # Score chip
        chip_y = head_y + 320
        cp = (frame - _f(0.35)) / _f(0.40) if frame >= _f(0.35) else 0
        cp = _ease_out_back(max(0.0, min(1.0, cp)), overshoot=1.5)
        if cp > 0 and n_total:
            ca = int(cp * exit_alpha)
            chip_text = f"_ / {n_total}"
            cf = _fnt(140, bold=True)
            tw = cf.getbbox(chip_text)[2] + 100
            th = 200
            cx = (W - tw) // 2
            overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.rounded_rectangle([cx, chip_y, cx + tw, chip_y + th], radius=40,
                                 fill=(30, 28, 80, int(220 * ca / 255)),
                                 outline=(*BRAND_LIGHT, ca), width=5)
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
            ImageDraw.Draw(img).text((W // 2, chip_y + th // 2), chip_text,
                                     font=cf, fill=WHITE, anchor="mm")
        # CTA line
        cta_y = chip_y + 320
        tp = (frame - _f(0.70)) / _f(0.40) if frame >= _f(0.70) else 0
        tp = _ease_out_cubic(max(0.0, min(1.0, tp)))
        if tp > 0:
            ta = int(tp * exit_alpha)
            tf = _fnt(56, bold=True)
            ImageDraw.Draw(img).text((W // 2, cta_y), "Пиши в комментах ↓",
                                     font=tf, fill=(*GREEN, ta), anchor="mm")
        # Badge + progress + footer
        _draw_badge(img, post, frame, total_frames)
        _draw_progress(ImageDraw.Draw(img), slide_idx, len(post.slides))
        _draw_footer(img)
        return np.array(img)

    if slide.kind == "quiz_timer":
        # Big pulsing countdown number that morphs 3 → 2 → 1.
        seconds = data.get("seconds", 3)
        # Divide slide into `seconds` segments
        seg = total_frames // max(seconds, 1)
        which = min(seconds - 1 - (frame // max(seg, 1)), seconds - 1)
        which = max(0, which)
        label = str(seconds - which)

        # pulse on each second
        seg_progress = (frame % max(seg, 1)) / max(seg, 1)
        pop = _ease_out_back(min(1.0, seg_progress * 2.0), overshoot=1.5) * (1 - seg_progress * 0.4)
        size = int(420 + 140 * pop)

        f = _fnt(size, bold=True)
        c = ORANGE if label == "1" else (YELLOW if label == "2" else BRAND_LIGHT)

        # halo
        halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        hr = int(280 + pop * 100)
        hd.ellipse([W//2 - hr, H//2 - hr, W//2 + hr, H//2 + hr],
                   fill=(*c, int(110 * pop)))
        halo = halo.filter(ImageFilter.GaussianBlur(hr // 3))
        img.paste(halo, mask=halo)

        _glow_text(img, W // 2, H // 2, label, f, c, radius=24, strength=0.9)

        # Question above
        q = data.get("question", "")
        if q:
            qf = _fnt(54, bold=True)
            for ln in _wrap(q, qf, W - 200)[:2]:
                ImageDraw.Draw(img).text((W // 2, 540), ln, font=qf, fill=WHITE, anchor="mm")
                break  # only first line near top

    elif slide.kind in ("quiz_question", "quiz_reveal"):
        question = data.get("question", "")
        options  = data.get("options", [])   # list of {letter, text, correct}

        # Question — large, top
        qf = _fnt(58, bold=True)
        q_prog = _ease_out_cubic(min(1.0, frame / max(int(total_frames * 0.18), 1)))
        wrapped_q = _wrap(question, qf, W - 160)
        line_h = qf.getbbox("Ag")[3] + 16
        q_y = 430
        q_alpha = int(q_prog * exit_alpha)
        for line in wrapped_q[:2]:
            ImageDraw.Draw(img).text((W // 2, q_y), line, font=qf,
                                     fill=(*WHITE, q_alpha), anchor="mm")
            q_y += line_h
        # accent underline
        ImageDraw.Draw(img).line([(W // 2 - 120, q_y + 4), (W // 2 + 120, q_y + 4)],
                                 fill=(*BRAND_LIGHT, int(180 * exit_alpha / 255)), width=4)

        # Options: 3 cards stacked
        n_opts = max(1, len(options))
        card_w = W - 160
        # On reveal slide, leave room below cards for explanation
        card_h = 140 if slide.kind == "quiz_reveal" else 170
        card_gap = 26
        block_h = n_opts * card_h + (n_opts - 1) * card_gap
        zone_top = q_y + 80
        zone_bot = (CONTENT_BOT - 170) if slide.kind == "quiz_reveal" else (CONTENT_BOT - 40)
        start_y = zone_top + max(0, ((zone_bot - zone_top) - block_h) // 2)
        card_x = (W - card_w) // 2

        for i, opt in enumerate(options[:3]):
            card_start = int(total_frames * 0.18) + i * _f(0.18)
            cp = (frame - card_start) / _f(0.40) if frame >= card_start else 0
            cp = max(0.0, min(1.0, cp))
            if cp <= 0:
                continue
            ease = _ease_out_back(cp, overshoot=1.2)
            slide_off = int((1 - ease) * 80)
            a = int(ease * exit_alpha)
            y = start_y + i * (card_h + card_gap) + slide_off

            state = "idle"
            if slide.kind == "quiz_reveal":
                # reveal kicks in slightly after entrance
                reveal_start = int(total_frames * 0.42)
                if frame >= reveal_start:
                    state = "correct" if opt.get("correct") else "wrong"

            img = _quiz_option_card(img, card_x, y, card_w, card_h,
                                    opt.get("letter", "A"), opt.get("text", ""),
                                    state=state, alpha=a)

        # On reveal slide — small explanation under cards
        if slide.kind == "quiz_reveal":
            exp = data.get("explanation", "")
            if exp:
                ef = _fnt(34)
                exp_line_h = ef.getbbox("Ag")[3] + 10
                wrapped_e = _wrap(exp, ef, W - 200)[:2]
                # Pin explanation to a fixed band above the footer (avoids overlap)
                exp_bottom = FOOTER_Y - 110
                ey = exp_bottom - exp_line_h * (len(wrapped_e) - 1)
                for ln in wrapped_e:
                    ImageDraw.Draw(img).text((W // 2, ey), ln, font=ef,
                                             fill=MUTED, anchor="mm")
                    ey += exp_line_h

    # Badge / progress / footer
    _draw_badge(img, post, frame, total_frames)
    _draw_progress(ImageDraw.Draw(img), slide_idx, len(post.slides))
    _draw_footer(img)
    return np.array(img)


# ── Dictionary-card renderer ──────────────────────────────────────────────────

def _render_dict_slide(post: Post, slide, slide_idx, frame, total_frames):
    """Minimalist black-on-cream dictionary entry."""
    arr = _make_bg_paper()
    # subtle grain
    arr = _add_grain(arr, frame + slide_idx * 47, strength=3.0)
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)

    INK       = (22, 20, 18)
    INK_SOFT  = (88, 80, 72)
    ACCENT    = (160, 30, 30)   # dictionary red

    enter_frames = int(total_frames * 0.30)
    exit_frames  = int(total_frames * 0.12)
    exit_start   = total_frames - exit_frames
    if frame >= exit_start:
        exit_t = (frame - exit_start) / max(exit_frames, 1)
        exit_alpha = int((1 - _ease_in_out(exit_t)) * 255)
    else:
        exit_alpha = 255

    d = slide.data or {}
    word     = d.get("word", "")
    ipa      = d.get("ipa", "")
    pos      = d.get("pos", "")
    meanings = d.get("meanings", [])
    example  = d.get("example", "")
    note     = d.get("note", "")          # e.g. "≠ актуальный"
    russian  = d.get("russian_hook", "")  # tiny Russian top hook

    # Top hook (small uppercase) — gives Russian context
    if russian:
        hf = _fnt(36, bold=True)
        ImageDraw.Draw(img).text((W // 2, 320), russian.upper(), font=hf,
                                 fill=INK_SOFT, anchor="mm")
        # tiny rule under it
        ImageDraw.Draw(img).line([(W // 2 - 60, 360), (W // 2 + 60, 360)],
                                 fill=ACCENT, width=3)

    # Word — huge, auto-shrinks to fit
    word_y = 500
    wp = _ease_out_back(min(1.0, frame / max(int(total_frames * 0.18), 1)), overshoot=1.2)
    if wp > 0:
        wf = _fit_font(word, max_w=W - 100, max_size=160, min_size=70, bold=True)
        wa = int(min(1.0, frame / max(int(total_frames * 0.15), 1)) * exit_alpha)
        slide_off = int((1 - wp) * 30)
        ImageDraw.Draw(img).text((W // 2, word_y + slide_off), word, font=wf,
                                 fill=(*INK, wa), anchor="mm")

    # IPA + pos under word
    meta_y = word_y + 130
    mp = (frame - _f(0.20)) / _f(0.35) if frame >= _f(0.20) else 0
    mp = max(0.0, min(1.0, mp))
    if mp > 0:
        ma = int(mp * exit_alpha)
        if ipa:
            ipf = _fnt_ipa(52)            # unicode-rich font for IPA glyphs
            ImageDraw.Draw(img).text((W // 2 - 40, meta_y), ipa, font=ipf,
                                     fill=(*INK_SOFT, ma), anchor="rm")
        if pos:
            pf = _fnt(44, bold=True)
            ImageDraw.Draw(img).text((W // 2 + 40, meta_y), pos, font=pf,
                                     fill=(*ACCENT, ma), anchor="lm")

    # Horizontal rule
    rule_y = meta_y + 70
    rp = (frame - _f(0.30)) / _f(0.35) if frame >= _f(0.30) else 0
    rp = _ease_out_cubic(max(0.0, min(1.0, rp)))
    if rp > 0:
        rule_w = int((W - 200) * rp)
        rx0 = (W - rule_w) // 2
        ImageDraw.Draw(img).line([(rx0, rule_y), (rx0 + rule_w, rule_y)],
                                 fill=(*INK, int(180 * exit_alpha / 255)), width=2)

    # Meanings (numbered)
    list_y = rule_y + 50
    mf = _fnt(54, bold=True)
    nf = _fnt(54, bold=True)
    line_h = mf.getbbox("Ag")[3] + 26
    for i, meaning in enumerate(meanings[:3]):
        item_start = _f(0.40) + i * _f(0.22)
        ip = (frame - item_start) / _f(0.35) if frame >= item_start else 0
        ip = _ease_out_cubic(max(0.0, min(1.0, ip)))
        if ip <= 0:
            continue
        ia = int(ip * exit_alpha)
        slide_off = int((1 - ip) * 30)
        # number
        ImageDraw.Draw(img).text((140, list_y + slide_off), f"{i+1}.", font=nf,
                                 fill=(*ACCENT, ia), anchor="lm")
        # meaning text — wrap
        wrapped = _wrap(meaning, mf, W - 280)
        for j, wl in enumerate(wrapped[:2]):
            ImageDraw.Draw(img).text((220, list_y + slide_off + j * line_h),
                                     wl, font=mf, fill=(*INK, ia), anchor="lm")
        list_y += line_h * max(1, len(wrapped[:2])) + 14

    # Track the bottom of meanings to layout example/note sequentially below
    content_bottom_y = list_y

    # Example (italic-like — use muted color)
    if example:
        ep = (frame - _f(1.10)) / _f(0.40) if frame >= _f(1.10) else 0
        ep = _ease_out_cubic(max(0.0, min(1.0, ep)))
        if ep > 0:
            ea = int(ep * exit_alpha)
            ef = _fnt(42)
            ex_y = content_bottom_y + 40
            quote = f"«{example}»"
            wrapped_ex = _wrap(quote, ef, W - 220)[:2]
            for wl in wrapped_ex:
                ImageDraw.Draw(img).text((W // 2, ex_y), wl, font=ef,
                                         fill=(*INK_SOFT, ea), anchor="mm")
                ex_y += ef.getbbox("Ag")[3] + 12
            content_bottom_y = ex_y

    # Note — placed right after example (with a soft separator), not pinned to bottom
    if note:
        nfp = (frame - _f(1.50)) / _f(0.40) if frame >= _f(1.50) else 0
        nfp = _ease_out_cubic(max(0.0, min(1.0, nfp)))
        if nfp > 0:
            na = int(nfp * exit_alpha)
            nff = _fit_font(note, max_w=W - 140, max_size=46, min_size=32, bold=True)
            ny = min(content_bottom_y + 60, FOOTER_Y - 180)
            # subtle separator
            ImageDraw.Draw(img).line(
                [(W // 2 - 40, ny - 26), (W // 2 + 40, ny - 26)],
                fill=(*ACCENT, int(140 * exit_alpha / 255)), width=2,
            )
            ImageDraw.Draw(img).text((W // 2, ny), note, font=nff,
                                     fill=(*ACCENT, na), anchor="mm")

    # Custom badge for dict — paper style
    _draw_dict_badge(img, post.tag, post.tag_color)
    _draw_progress_dark(ImageDraw.Draw(img), slide_idx, len(post.slides))
    _draw_dict_footer(img)
    return np.array(img)


def _draw_dict_badge(img: Image.Image, tag: str, color: tuple) -> None:
    draw = ImageDraw.Draw(img)
    tf = _fnt(38, bold=True)
    tw = _measure_text(tf, tag) + 56
    th = 64
    tx = (W - tw) // 2
    ty = 220
    INK = (22, 20, 18)
    draw.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=32,
                           outline=INK, width=3)
    _draw_text_with_emoji(img, W // 2, ty + th // 2, tag, tf, INK, anchor="mm")


def _draw_progress_dark(draw: ImageDraw.ImageDraw, current: int, total: int) -> None:
    dot_r = 6; gap = 22
    width = total * (dot_r * 2) + (total - 1) * gap
    sx = (W - width) // 2
    y = 180
    for i in range(total):
        x = sx + i * (dot_r * 2 + gap) + dot_r
        col = (22, 20, 18) if i == current else (200, 190, 170)
        draw.ellipse([x - dot_r, y - dot_r, x + dot_r, y + dot_r], fill=col)


def _draw_dict_footer(img: Image.Image) -> None:
    draw = ImageDraw.Draw(img)
    INK = (22, 20, 18)
    draw.line([(W // 2 - 70, FOOTER_Y - 44), (W // 2 + 70, FOOTER_Y - 44)],
              fill=(160, 30, 30), width=2)
    draw.text((W // 2, FOOTER_Y), "@engspeechtg",
              font=_fnt(52, bold=True), fill=INK, anchor="mm")
    draw.text((W // 2, FOOTER_Y + 64), "engspeech dictionary",
              font=_fnt(34), fill=(120, 110, 100), anchor="mm")


# ── POV renderer ──────────────────────────────────────────────────────────────

def _render_pov_slide(post: Post, slide, particles, slide_idx, frame, total_frames):
    """Cinematic POV: context tag → big quoted English line → reaction line."""
    arr = _make_bg_cinema()
    arr = _add_light_sweep(arr, frame, slide_idx, total_frames)
    arr = _render_particles(arr, particles, frame + slide_idx * 300)
    arr = _add_grain(arr, frame + slide_idx * 300, strength=8.0)
    img = Image.fromarray(arr)

    exit_frames = int(total_frames * 0.12)
    exit_start = total_frames - exit_frames
    if frame >= exit_start:
        exit_t = (frame - exit_start) / max(exit_frames, 1)
        exit_alpha = int((1 - _ease_in_out(exit_t)) * 255)
    else:
        exit_alpha = 255

    d = slide.data or {}
    context  = d.get("context", "")       # "POV: ты на собеседовании"
    line_en  = d.get("line_en", "")       # "I'm so embarrassed"
    reaction = d.get("reaction", "")      # "ты только что сказал «беременна»"
    line_color = COLOR_MAP.get(d.get("color", "YELLOW"), YELLOW)

    # Context — small label near top of safe zone (above letterbox area is black)
    cp = _ease_out_cubic(min(1.0, frame / max(_f(0.30), 1)))
    if cp > 0 and context:
        ca = int(cp * exit_alpha)
        max_w = W - 160
        # Auto-shrink font until single-line fits, then fall back to 2-line wrap
        ctx_text = context.upper()
        size = 46
        cf = _fnt(size, bold=True)
        while size > 32 and cf.getbbox(ctx_text)[2] > max_w:
            size -= 2
            cf = _fnt(size, bold=True)
        wrapped = _wrap(ctx_text, cf, max_w)[:2]
        line_h = cf.getbbox("Ag")[3] + 8
        block_h = line_h * len(wrapped)
        y0 = 380 - block_h // 2 + line_h // 2
        for i, ln in enumerate(wrapped):
            ImageDraw.Draw(img).text((W // 2, y0 + i * line_h), ln, font=cf,
                                     fill=(*BRAND_LIGHT, ca), anchor="mm")
        # Underline spans the actual rendered last line
        last_w = cf.getbbox(wrapped[-1])[2]
        last_y = y0 + (len(wrapped) - 1) * line_h + line_h // 2 + 10
        ImageDraw.Draw(img).line([(W // 2 - last_w // 2, last_y),
                                  (W // 2 + last_w // 2, last_y)],
                                 fill=(*BRAND_LIGHT, int(180 * exit_alpha / 255)),
                                 width=3)

    # Main quoted line — huge subtitle look
    lp = (frame - _f(0.25)) / _f(0.55) if frame >= _f(0.25) else 0
    lp = max(0.0, min(1.0, lp))
    if lp > 0 and line_en:
        ease = _ease_out_back(lp, overshoot=1.25)
        la = int(ease * exit_alpha)
        slide_off = int((1 - ease) * 60)
        quote = f"«{line_en}»"
        # Auto-shrink so very long lines wrap nicely
        f_big = _fit_font(quote, max_w=W - 160, max_size=96, min_size=64, bold=True)
        wrapped = _wrap(quote, f_big, W - 160)
        line_h = f_big.getbbox("Ag")[3] + 30
        block_h = line_h * len(wrapped)
        # Center vertically (between context and reaction zones)
        cy = H // 2 - block_h // 2
        for wl in wrapped[:3]:
            # glow halo
            if la > 60:
                layer = img.copy()
                _glow_text(layer, W // 2, cy + slide_off, wl, f_big, line_color,
                           radius=22, strength=0.75)
                img = Image.blend(img, layer, la / 255)
            cy += line_h

    # Reaction — small italics under main line, in muted
    rp = (frame - _f(0.85)) / _f(0.45) if frame >= _f(0.85) else 0
    rp = _ease_out_cubic(max(0.0, min(1.0, rp)))
    if rp > 0 and reaction:
        ra = int(rp * exit_alpha)
        rf = _fnt(44)
        ry = H // 2 + 280
        for wl in _wrap(reaction, rf, W - 220)[:2]:
            ImageDraw.Draw(img).text((W // 2, ry), wl, font=rf,
                                     fill=(*MUTED, ra), anchor="mm")
            ry += rf.getbbox("Ag")[3] + 12

    # Badge / progress sit just below top letterbox bar
    _draw_badge(img, post, frame, total_frames)
    _draw_progress(ImageDraw.Draw(img), slide_idx, len(post.slides))
    _draw_footer(img)
    return np.array(img)


# ── Main renderer ──────────────────────────────────────────────────────────────

def render_frame(post: Post, particles: list[dict],
                 slide_idx: int, frame: int, total_frames: int) -> np.ndarray:

    slide = post.slides[slide_idx]

    # ── Dispatch to alternate renderers based on slide.kind / post.format
    if slide.kind == "dict" or post.format == "dict":
        return _render_dict_slide(post, slide, slide_idx, frame, total_frames)
    if slide.kind == "pov" or post.format == "pov":
        return _render_pov_slide(post, slide, particles, slide_idx, frame, total_frames)
    if slide.kind.startswith("quiz") or post.format == "quiz":
        return _render_quiz_slide(post, slide, particles, slide_idx, frame, total_frames)

    # ── Background (gradient + light sweep + particles + grain)
    arr = _make_bg()
    arr = _add_light_sweep(arr, frame, slide_idx, total_frames)
    arr = _render_particles(arr, particles, frame + slide_idx * 300)
    arr = _add_grain(arr, frame + slide_idx * 300)

    img  = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)

    # ── Animation phases
    enter_frames = int(total_frames * 0.30)   # first 30% = entrance
    exit_frames  = int(total_frames * 0.12)   # last 12% = exit
    hold_start   = enter_frames
    exit_start   = total_frames - exit_frames

    # ── Cinematic transition windows
    INTRO_FRAMES = _f(0.27)   # zoom-in + un-blur
    OUTRO_FRAMES = _f(0.20)   # zoom-out + blur-out

    # Overall exit fade
    if frame >= exit_start:
        exit_t = (frame - exit_start) / max(exit_frames, 1)
        exit_alpha = int((1 - _ease_in_out(exit_t)) * 255)
    else:
        exit_alpha = 255

    # ── Split-screen branch
    if slide.is_split:
        img = _render_split_content(img, slide, frame, total_frames, exit_alpha)
        _draw_badge(img, post, frame, total_frames)
        draw_after = ImageDraw.Draw(img)
        _draw_progress(draw_after, slide_idx, len(post.slides))
        _draw_footer(img)
        # Cinematic transition for split slides too
        if frame < INTRO_FRAMES:
            t = frame / max(INTRO_FRAMES - 1, 1)
            ease = _ease_out_cubic(t)
            img = _apply_zoom_blur(img, 1.06 - 0.06 * ease, 6.0 * (1.0 - ease))
        elif frame >= total_frames - OUTRO_FRAMES:
            t = (frame - (total_frames - OUTRO_FRAMES)) / max(OUTRO_FRAMES, 1)
            ease = _ease_in_out(t)
            img = _apply_zoom_blur(img, 1.0 - 0.06 * ease, 5.0 * ease)
        return np.array(img)

    # ── Slide layout
    layout  = _layout(slide.lines, CONTENT_W)
    total_h = sum(lh * max(len(ws), 1) for _, ws, lh in layout)
    base_y  = CONTENT_TOP + (CONTENT_BOT - CONTENT_TOP - total_h) // 2

    # ── Content lines (staggered entrance)
    LINE_STAGGER = _f(0.33)   # ~10 @ 30fps, ~20 @ 60fps
    LINE_ENTER   = _f(0.60)   # ~18 @ 30fps, ~36 @ 60fps

    # Track hero text positions for bloom effect
    hero_blooms = []  # (x, y, color, peak_frame, size)

    y = base_y
    for line_i, (ln, wrapped, lh) in enumerate(layout):
        if not wrapped:
            y += lh
            continue

        line_start = line_i * LINE_STAGGER
        line_prog  = (frame - line_start) / LINE_ENTER if frame >= line_start else 0
        line_prog  = max(0.0, min(1.0, line_prog))

        if line_prog <= 0:
            y += lh * len(wrapped)
            continue

        # Entrance: slide up + fade in (hero = scale-pop, others = slide)
        if ln.bold and ln.size >= 78:
            enter_t = _ease_out_back(line_prog, overshoot=1.3)
        else:
            enter_t = _ease_out_cubic(line_prog)

        alpha      = int(enter_t * exit_alpha)
        slide_off  = int((1 - _ease_out_cubic(line_prog)) * 70)

        # Subtle float after entrance (breathe effect)
        if frame > hold_start:
            breathe_t   = (frame - hold_start) / max(total_frames - hold_start, 1)
            breathe_off = int(np.sin(breathe_t * np.pi * 3 + line_i) * 4)
        else:
            breathe_off = 0

        f = _fnt(ln.size, ln.bold)
        # Hero text: bloom appears just as the text settles (~70-100% of entrance)
        is_hero = ln.bold and ln.size >= 90
        for wl in wrapped:
            draw_y = y + lh // 2 + slide_off + breathe_off

            # Need glow? Only for non-white, non-muted colors
            needs_glow = ln.color not in (WHITE, MUTED)

            if needs_glow and alpha > 40:
                # Render via glow helper
                # Temporarily apply alpha by compositing
                layer = img.copy()
                _glow_text(layer, W // 2, draw_y, wl, f, ln.color,
                           radius=16, strength=0.6)
                # Blend layer onto img with alpha
                img = Image.blend(img, layer, alpha / 255)
                draw = ImageDraw.Draw(img)
            else:
                # Direct draw with alpha via RGBA
                rgba_col = (*ln.color, alpha)
                draw.text((W // 2, draw_y), wl, font=f, fill=rgba_col, anchor="mm")

            # Record hero bloom — fires once near end of entrance for big bold text
            if is_hero and alpha > 200:
                # Peak frame = when line just finished entering
                peak_frame = line_i * LINE_STAGGER + LINE_ENTER
                # Render bloom if frame is within ±6 of peak
                bloom_dist  = abs(frame - peak_frame)
                bloom_range = _f(0.27)  # ~0.27 sec window
                if bloom_dist < bloom_range:
                    bloom_strength = (bloom_range - bloom_dist) / bloom_range
                    bloom_r = int(180 + 90 * (1 - bloom_strength))  # grows as it fades
                    img = _hero_bloom(
                        img, W // 2, draw_y, bloom_r,
                        ln.color if ln.color != WHITE else BRAND_LIGHT,
                        bloom_strength * 0.6,
                    )
                    draw = ImageDraw.Draw(img)

            y += lh

    # ── Badge + progress
    _draw_badge(img, post, frame, total_frames)
    _draw_progress(draw, slide_idx, len(post.slides))

    # ── Footer (always visible)
    _draw_footer(img)

    # ── Cinematic transitions (zoom + blur in/out)
    if frame < INTRO_FRAMES:
        # Slide zoom-in: starts 1.06 scale + 6 blur, settles to 1.0 + 0
        t = frame / max(INTRO_FRAMES - 1, 1)
        ease = _ease_out_cubic(t)
        scale = 1.06 - 0.06 * ease
        blur  = 6.0 * (1.0 - ease)
        img = _apply_zoom_blur(img, scale, blur)
    elif frame >= total_frames - OUTRO_FRAMES:
        # Slide zoom-out: scale 1.0 → 0.94 + blur 0 → 5
        t = (frame - (total_frames - OUTRO_FRAMES)) / max(OUTRO_FRAMES, 1)
        ease = _ease_in_out(t)
        scale = 1.0 - 0.06 * ease
        blur  = 5.0 * ease
        img = _apply_zoom_blur(img, scale, blur)

    return np.array(img)


# ── TTS ────────────────────────────────────────────────────────────────────────

async def _tts(text: str, out_path: str) -> bool:
    try:
        import edge_tts
        comm = edge_tts.Communicate(text, voice="ru-RU-DmitryNeural")
        await comm.save(out_path)
        return os.path.exists(out_path) and os.path.getsize(out_path) > 0
    except Exception as e:
        print(f"  TTS: {e}")
        return False


# ── Music ──────────────────────────────────────────────────────────────────────

def _get_music() -> str | None:
    files = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    return str(random.choice(files)) if files else None


# ── Video composer ─────────────────────────────────────────────────────────────

async def generate_video(post: Post, out_path: Path) -> None:
    try:
        from moviepy import AudioFileClip, CompositeAudioClip, ImageSequenceClip, concatenate_audioclips
        _v2 = True
    except ImportError:
        from moviepy.editor import AudioFileClip, CompositeAudioClip, ImageSequenceClip, concatenate_audioclips
        _v2 = False

    def _sub(clip, t_start, t_end):
        return clip.subclipped(t_start, t_end) if _v2 else clip.subclip(t_start, t_end)

    def _vol(clip, v):
        return clip.with_volume_scaled(v) if _v2 else clip.volumex(v)

    def _set_dur(clip, d):
        return clip.with_duration(d) if _v2 else clip.set_duration(d)

    def _set_audio(clip, a):
        return clip.with_audio(a) if _v2 else clip.set_audio(a)

    particles = _make_particles(seed=hash(post.slug) % 10000)
    frames: list[np.ndarray] = []

    # Choose insert frames for this post — punch transitions between slides.
    # Style depends on format. Inserts only if 4+ slides.
    inserts: dict[int, tuple[str, tuple]] = {}
    n_slides = len(post.slides)
    if n_slides >= 4:
        if post.format == "hot_take":
            inserts[1] = ("СТОП.", RED)
            if n_slides >= 5:
                inserts[n_slides - 1] = ("ВНИМАНИЕ", YELLOW)
        elif post.format == "split":
            inserts[1] = ("vs", PURPLE)
        elif post.format == "quiz":
            # punch insert right before the reveal slide of the (first) quiz
            for i, sl in enumerate(post.slides):
                if sl.kind == "quiz_reveal":
                    inserts[i] = ("ОТВЕТ", GREEN)
                    break
        elif post.format in ("dict", "pov"):
            # different aesthetic — skip the brand-bg inserts
            pass
        elif post.format == "standard":
            inserts[n_slides - 1] = ("•••", BRAND_LIGHT)

    INSERT_FRAMES = _f(0.40)   # 0.4 sec at any FPS

    for si, slide in enumerate(post.slides):
        # Insert frame BEFORE this slide (if scheduled)
        if si in inserts:
            label, color = inserts[si]
            for fi in range(INSERT_FRAMES):
                frames.append(_render_insert_frame(post, label, color, particles, fi, INSERT_FRAMES))

        n = int(FPS * slide.duration)
        for fi in range(n):
            frames.append(render_frame(post, particles, si, fi, n))

    clip = ImageSequenceClip(frames, fps=FPS)

    # TTS
    tts_tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tts_tmp.close()
    has_tts = await _tts(post.tts, tts_tmp.name)

    audio = []
    if has_tts:
        try:
            tc = AudioFileClip(tts_tmp.name)
            if tc.duration > clip.duration:
                clip = _set_dur(clip, tc.duration + 0.5)
            audio.append(_vol(_sub(tc, 0, min(tc.duration, clip.duration)), 1.0))
        except Exception as e:
            print(f"  TTS audio: {e}")

    music = _get_music()
    if music:
        try:
            mc = AudioFileClip(music)
            if mc.duration < clip.duration:
                mc = concatenate_audioclips([mc] * (int(clip.duration / mc.duration) + 1))
            audio.append(_vol(_sub(mc, 0, clip.duration), 0.18))
        except Exception as e:
            print(f"  Music: {e}")

    if audio:
        clip = _set_audio(clip, CompositeAudioClip(audio))

    # Encode at MAX quality so TikTok's re-encoder has tons of detail to keep.
    # • CRF 14 = visually lossless
    # • preset slow = better compression efficiency at same CRF
    # • maxrate cap at 14M with 16M buffer = avoids bitrate spikes which
    #   TikTok's transcoder handles badly
    # • yuv420p + high profile = standard mobile-compatible
    # • +faststart = atom at the head, faster TikTok upload analysis
    # • Audio 192kbps AAC = clean speech/music
    clip.write_videofile(
        str(out_path),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        logger=None,
        ffmpeg_params=[
            "-crf", "16",
            "-preset", "medium",
            "-pix_fmt", "yuv420p",
            "-profile:v", "high",
            "-level", "4.2",
            "-maxrate", "14M",
            "-bufsize", "16M",
            "-movflags", "+faststart",
            "-b:a", "192k",
            "-ar", "48000",
        ],
    )

    if os.path.exists(tts_tmp.name):
        os.unlink(tts_tmp.name)

    print(f"  ✓ {out_path.name}  ({len(frames)/FPS:.1f}s)")


# ── AI content generator ───────────────────────────────────────────────────────

_STRATEGY_BLOCK = """
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎬 HOOKS — first 3 seconds decide the video. Use one of these patterns:
  ✅ Вопрос-крючок:      "Знаешь подвох?"  "Ты в курсе?"  "Сможешь?"
  ✅ Контраст:           "Школа vs Жизнь"  "Учебник vs Native"
  ✅ Цена ошибки:        "За это слово увольняют"  "Один звук — и ты в неловкой ситуации"
  ✅ Цифра + обещание:   "3 слова которые ты учишь зря"  "5 фраз для интервью"
  ✅ Соц.доказательство: "99% русских говорят это неправильно"  "Все путают эти 2 слова"
  ✅ POV / ситуация:     "POV: тебя позвали на интервью"  "Ты на свидании и…"

🚫 BANNED hooks (instant scroll-past):
  ❌ "Привет, сегодня я расскажу..."
  ❌ "Hi guys"
  ❌ "А вы знали что..."
  ❌ Logo / brand mention в первом кадре

📝 CAPTION RULES (always Russian, always 2-3 sentences):
  - 1-2 lines суть видео (что узнал)
  - ОБЯЗАТЕЛЬНО заканчивается ОТКРЫТЫМ вопросом-триггером комментариев:
    "А ты как говоришь?"  "Согласен?"  "Знал?"  "У кого было такое?"  "Чё думаешь?"
  - Без markdown, без ссылок (TikTok режет охват за ссылки в caption).

🏷 HASHTAG PYRAMID (15-20 total, exactly this structure):
  Tier 1 — 3 широких (1M+):    #english #английскийязык #learnenglish
  Tier 2 — 5 средних:          подобрать 5 по теме видео (#falsefriends, #phrasalverbs, #englishtips и т.п.)
  Tier 3 — 7-8 нишевых:        #engspeech #разговорныйанглийский #английскийпорусски и др. узкие
  Tier 4 — 2-3 трендовых дня:  свежие relevant hashtags (#английскийдляновичков и т.п.)
  ❌ NEVER use: #fyp #foryou #foryoupage #viral (myths, kill reach)

🎯 TOPIC FOCUS (these work in our niche):
  ✅ False friends  ·  Silent letters  ·  Phrasal verbs  ·  Современный сленг
  ✅ Произношение для русских (W vs V, TH, R)  ·  Грамматические ловушки
  ❌ AVOID basic grammar (be/am/is, what is your name) — flop topics
  ❌ AVOID "Топ-10 фраз для собеседования" cliché — overdone
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""


_AI_SYSTEM = """\
You are a viral TikTok script writer for EngSpeech — English learning for Russian-speaking audience.
Create punchy, viral short-video scripts that stop the scroll.

Return ONLY valid JSON (no markdown, no extra text):
{
  "tag": "CATEGORY in Russian CAPS",
  "tag_color": "COLOR_NAME",
  "slug": "short_english_slug",
  "tts": "Russian voice-over 2-4 sentences",
  "caption": "TikTok post description in Russian, 2-3 sentences with emoji and engagement hook",
  "hashtags": "15-20 hashtags mixed Russian/English",
  "slides": [
    {
      "duration": 2.8,
      "lines": [
        {"text": "TEXT", "style": "STYLE", "color": "COLOR_NAME"}
      ]
    }
  ]
}

CATEGORIES: СЛОВО-ЛОВУШКА, ПРОИЗНОШЕНИЕ, ОШИБКА, СИНОНИМЫ, СЛЕНГ, ГРАММАТИКА, ЛАЙФХАК, ФРАЗОВЫЙ ГЛАГОЛ
COLORS: WHITE, RED, GREEN, YELLOW, BLUE, PURPLE, ORANGE, MUTED
STYLES:
  T = huge bold title (104px) — use for the HOOK, 1 per slide max
  B = big bold word (82px) — for key vocabulary
  M = medium body text (56px) — explanation
  S = small muted text (42px) — example sentence or note
  G = empty gap line (no text field needed)

🌍 LANGUAGE RULES (CRITICAL — audience is Russian-speaking learners):
- ALL hooks, intros, questions, exclamations, explanations, takeaways = РУССКИЙ
- ONLY the English vocabulary/phrase being TAUGHT = ENGLISH
- Russian = the GLUE that holds the video together. English = the JEWEL it surrounds.
- DO NOT make slides entirely in English. A slide that's all English fails — the viewer can't read it.
- Pattern per slide: [Russian hook/context] + [English target word/phrase] + [Russian payoff/translation]
- ❌ BAD: ["Discover", "FALSE FRIENDS", "Don't get tricked!"]  (all English)
- ✅ GOOD: ["Знаешь подвох?", "FALSE FRIENDS", "осторожно — ловушка!"]
- Use English ONLY for the target language items. Pronunciation tips, idiom literal meanings,
  example sentences with English — that's fine. Everything else: Russian.

🎯 CONCRETENESS RULES (MOST IMPORTANT — without these the viewer is lost):
- The video MUST teach a CONCRETE thing. Not a vague concept, not meta-talk about learning.
- Show AT LEAST 2 specific English words/phrases that the viewer will REMEMBER.
- Slide 2 OR slide 3 must contain a real English example in big bold text.
- ❌ ABSTRACT (FAIL): topic "False friends" → slides talk about "ловушки", "осторожно", "учить правильно" — viewer learns ZERO actual words.
- ✅ CONCRETE (PASS): topic "False friends" → slides show "ACTUAL ≠ актуальный", "MAGAZINE ≠ магазин", "FABRIC ≠ фабрика" with translations.
- For ANY topic — figure out what 2-3 specific words/phrases / facts the viewer leaves with. List them on slides.
- The hook is Russian, BUT slides 2-4 must have ENGLISH content that's the actual lesson.

RULES:
- 4-6 slides. First slide = hook that makes someone stop scrolling
- Slide 1: Russian provocative hook + the target English word/phrase in T or B style
- Slides 2-4: reveal the CONCRETE examples (2-3 specific English words/phrases with translations). Use RED for wrong, GREEN for correct, YELLOW for key terms.
- Last slide: memorable takeaway in Russian + one final English example
- Max 3 lines per slide (excluding gaps). Short text per line.
- tts narrates the SPECIFIC examples in Russian (not abstract — say the actual words)
- caption: engaging, ends with a question to boost comments\
"""


_AI_SYSTEM_SPLIT = """\
You are a viral TikTok script writer for EngSpeech (English for Russian speakers).
Format: SPLIT-SCREEN COMPARISON. Each slide shows TWO columns side-by-side.

Return ONLY valid JSON:
{
  "tag": "СПЛИТ in Russian CAPS — e.g. РУС vs АНГЛ, ФОРМАЛЬНО vs НЕФОРМАЛЬНО, A1 vs C2",
  "tag_color": "COLOR_NAME",
  "slug": "short_english_slug",
  "tts": "Russian voice-over 2-4 sentences contrasting both sides",
  "caption": "TikTok description in Russian, 2-3 sentences, ends with comment-bait question",
  "hashtags": "15-20 hashtags mixed Russian/English",
  "slides": [
    {
      "duration": 3.0,
      "left_title":  "Что говорят русские",
      "right_title": "Что говорят они",
      "left_lines":  [{"text": "Hello!",       "style": "B", "color": "WHITE"}],
      "right_lines": [{"text": "What's up?",   "style": "B", "color": "GREEN"}]
    }
  ]
}

COLORS: WHITE, RED, GREEN, YELLOW, BLUE, PURPLE, ORANGE, MUTED
STYLES (limited for split mode):
  B = big bold word (72px) — main phrase / key word
  M = medium text (46px) — short explanation
  S = small muted text (36px) — tiny note

RULES:
- 4-5 slides. Each slide is ONE concept compared across two columns.
- Slide 1: HOOK comparison — most surprising contrast. left/right titles tease the divide.
- Each column gets MAX 2-3 short lines (vocab/phrase + optional micro-comment).
- Keep text SHORT — they live in narrow columns. Max ~14 chars per line on B style.
- Use the SAME concept on both sides (don't pick unrelated things).
- titles must be max 3 words each, will be uppercased in render.
- left_lines = first column (typically what student knows/wrong/basic).
- right_lines = second column (typically the upgrade/correct/native).
- tts narrates the contrast in Russian, 2-4 sentences.

POSSIBLE COMPARISON ANGLES (pick one per video, or mix):
- "русский кальк vs native" ("How are you?" vs "What's up?")
- "формально vs неформально"
- "A1/A2 vs B2+ / Native"
- "британский vs американский"
- "школьный английский vs реальный"

🌍 LANGUAGE RULES (CRITICAL — audience is Russian):
- left_title and right_title MUST be in Russian (e.g. "Школа", "Native", "Формально", "Неформально")
- left_lines / right_lines: ENGLISH for the actual phrase / word being compared.
- Optional S-style micro-comments under English phrases: RUSSIAN (e.g. "звучит сухо", "как они реально говорят")
- Pattern per column: B-line = ENGLISH phrase, optional S-line = Russian comment.
- ❌ BAD: titles "Formal" vs "Casual" (English), phrases also English → all English video.
- ✅ GOOD: titles "Формально" vs "Неформально", phrases "How are you?" vs "Sup?"
- TTS and caption — always Russian.\
"""


_AI_SYSTEM_HOT = """\
You are a viral TikTok script writer for EngSpeech (English for Russian speakers).
Format: HOT TAKE — provocative claim that triggers comments and shares.

Return ONLY valid JSON:
{
  "tag": "🔥 ХОТ ТЕЙК",
  "tag_color": "RED",
  "slug": "short_english_slug",
  "tts": "Russian voice-over 3-5 sentences — controversial claim + 3 arguments + soft resolution",
  "caption": "TikTok description in Russian — restate the claim, ends with 'Согласен?' or polarising question to spark comments",
  "hashtags": "15-20 hashtags mixed Russian/English",
  "slides": [
    {
      "duration": 2.8,
      "lines": [
        {"text": "TEXT", "style": "STYLE", "color": "COLOR_NAME"}
      ]
    }
  ]
}

COLORS: WHITE, RED, GREEN, YELLOW, BLUE, PURPLE, ORANGE, MUTED
STYLES:
  T = huge bold title (104px) — for the HOT TAKE statement, 1 per slide max
  B = big bold word (82px) — punchlines
  M = medium body text (56px) — argument body
  S = small muted text (42px) — small example/note
  G = empty gap line

STRUCTURE (5 slides):
1. HOOK — bold provocative claim in T style. Use RED or ORANGE for shock.
   Examples: "Учить английский по сериалам — ВРАНЬЁ", "Дуолинго НЕ работает", "Ты учишь не те слова"
2-4. THREE ARGUMENTS supporting the claim. Each: 1 B-headline + 1-2 M body lines.
   Use RED/YELLOW to highlight pain points, GREEN for the suggested alternative.
5. SOFT RESOLUTION — give the actual better approach. End with comment-bait line (e.g. "согласен?").

RULES:
- The hook must be a CLAIM, not a question. It must feel slightly wrong on first read — that's what drives engagement.
- Don't be edgy without substance. The claim must have a defensible argument behind it.
- Don't insult the audience. Insult the METHOD/TOOL/MYTH, not people.
- Hot take is about English-learning APPROACH, METHODS, COMMON MYTHS, BAD ADVICE — not vocab topics.
- If the topic is a vocab/grammar topic (e.g. "false friends", "phrasal verbs"), reframe as a method critique
  (e.g. "Заучивать false friends списками — пустая трата времени. Вот почему 👇")
  AND still include 2-3 SPECIFIC English examples on slides.
- Max 3 lines per slide. SHORT text — TikTok readers scroll fast.

🎯 CONCRETENESS RULES (MOST IMPORTANT — make the video actionable):
- Even hot takes must teach. Show AT LEAST 2 specific English words/phrases on slides as examples.
- Each argument slide should include a concrete English word/phrase + Russian explanation.
- ❌ ABSTRACT FAIL: ["Ложные друзья переоценены", "Зачем зацикливаться?", "Учить легко!"]  (viewer learns 0 words)
- ✅ CONCRETE WIN: ["Списки false friends — фигня", "ACTUAL ≠ актуальный — это вы и так знаете", "лучше — учить в контексте"]
- The "soft resolution" slide must give a CONCRETE alternative action, not abstract advice.

🌍 LANGUAGE RULES (CRITICAL — audience is Russian):
- ALL slide text default = РУССКИЙ. The provocative claim, arguments, resolution — all Russian.
- ENGLISH only for the specific examples being mentioned (English phrases the viewer is supposed to learn or recognize).
- ❌ BAD: ["Watching shows = MYTH", "It's not enough", "Do active practice"]  (all English)
- ✅ GOOD: ["Сериалы НЕ научат тебя говорить", "пассивный ввод ≠ выход", "speak it out"]
- TTS and caption — always Russian.\
"""


_AI_SYSTEM_QUIZ = """\
You are a viral TikTok script writer for EngSpeech (English for Russian speakers).
Format: QUIZ — interactive question with 3 options A/B/C, countdown timer, reveal.

Return ONLY valid JSON:
{
  "tag": "🎯 КВИЗ",
  "tag_color": "PURPLE",
  "slug": "short_english_slug",
  "tts": "Russian voice-over for ALL quizzes back to back: read each question + options + answer briefly, build pacing. END with 'Сколько угадал? Пиши в комментах'. ~1 short sentence per quiz item + final CTA.",
  "caption": "Russian description — tease the theme, ends with 'Сколько из N угадал? Пиши в комментах ↓'",
  "hashtags": "15-20 hashtags mixed Russian/English",
  "quizzes": [
    {
      "question": "Russian question about a CONCRETE English word/phrase, e.g. 'Что значит ACTUAL?' or 'Как сказать «я смущён» по-английски?'",
      "options": [
        {"letter": "A", "text": "Russian short option (≤4 words)", "correct": false},
        {"letter": "B", "text": "Russian short option (≤4 words)", "correct": true},
        {"letter": "C", "text": "Russian short option (≤4 words)", "correct": false}
      ],
      "explanation": "1 short Russian sentence why B is correct. Mention the actual English word."
    }
  ]
}

RULES:
- Generate EXACTLY 5-6 quiz items in the "quizzes" array. Each item = 3 slides (question→timer→reveal).
- All quizzes must share a THEME (one topic — e.g. all false friends, all phrasal verbs, all silent letters). Build difficulty: easier → harder.
- Each QUESTION targets a DIFFERENT specific English word/phrase — no repeats.
- The QUESTION must be SHORT, in Russian, asking about a SPECIFIC English word/phrase.
- Options are SHORT (max 4 words each), one of them clearly correct.
- Exactly ONE option has "correct": true.
- The English target word/phrase MUST appear in the question text in CAPS — e.g. "Что значит ACTUAL?", "Как сказать «договорились»?" with ACTUAL/BREAK UP/etc visible.
- explanation: 1 short sentence, Russian, ends with the correct English answer in CAPS.
- LANGUAGE: TTS, caption, options, explanation all in Russian. Only the target English word(s) in English.\
"""


_AI_SYSTEM_DICT = """\
You are a viral TikTok script writer for EngSpeech (English for Russian speakers).
Format: DICTIONARY CARDS — Oxford-style entries on cream paper. 3-4 words shown one per slide.

Return ONLY valid JSON:
{
  "tag": "📖 СЛОВАРЬ",
  "tag_color": "RED",
  "slug": "short_english_slug",
  "tts": "Russian voice-over reading each entry word, its meaning, example. 4-6 sentences.",
  "caption": "Russian description — what 3-4 words you learn. Comment-bait ('Какое слово удивило?')",
  "hashtags": "15-20 hashtags mixed Russian/English",
  "entries": [
    {
      "russian_hook": "ОПТИОНАЛЬНО — 2-4 words Russian uppercase hook ('ловушка', 'не путай!') — appears small on top",
      "word": "actual",
      "ipa": "/ˈæktʃuəl/",
      "pos": "adj.",
      "meanings": ["фактический, реальный", "существующий"],
      "example": "the actual cost was higher",
      "note": "≠ актуальный"
    }
  ]
}

RULES:
- 3-4 entries. Each becomes ONE slide. Pick words that share a theme (false friends, silent letters, slang, etc.).
- word: the English lemma in lowercase (we render it huge).
- ipa: real IPA transcription with slashes.
- pos: short part of speech: adj. / n. / v. / phr. / sl.
- meanings: 1-2 short Russian glosses (max ~3 words each).
- example: ONE short English example sentence (no quotes — we add them).
- note: SHORT comparison / warning in Russian — for false friends "≠ X", for slang "= sl.", for silent letters "B молчит" etc. Optional but recommended.
- russian_hook: optional 2-4 word uppercase Russian hook ("ЛОВУШКА", "НЕ ПУТАЙ!", "СЛЕНГ 2026"). Use it sparingly — not on every slide.
- LANGUAGE: word/ipa/example in English. Everything else Russian. TTS / caption Russian.\
"""


_AI_SYSTEM_POV = """\
You are a viral TikTok script writer for EngSpeech (English for Russian speakers).
Format: POV — cinematic mini-scenes. Each slide = ONE situation with a punchline English line.

Return ONLY valid JSON:
{
  "tag": "🎬 POV",
  "tag_color": "YELLOW",
  "slug": "short_english_slug",
  "tts": "Russian voice-over telling the scenes like a story. 4-6 sentences. Russian only.",
  "caption": "Russian description — 1 line setup + comment-bait ('У кого было такое?')",
  "hashtags": "15-20 hashtags mixed Russian/English",
  "scenes": [
    {
      "context": "POV: ты на собеседовании в США",
      "line_en": "I'm so embarrassed about my English",
      "reaction": "ты только что сказал «я беременна»",
      "color": "RED"
    }
  ]
}

🎬 NARRATIVE RULES (CRITICAL — без этого видео не работает):
- The video is ONE STORY following ONE character through ONE specific situation, beat by beat.
- Slides are SEQUENTIAL BEATS of that story — NOT independent phrases. Each slide moves the plot forward.
- The viewer should feel: "I see this person living through it scene by scene."

📐 STRUCTURE (4-5 scenes, one beat each — strict story arc):
  Beat 1 — SETUP: первое действие героя (вход в место, первая фраза). Часто RED (типичная русская ошибка).
  Beat 2 — COMPLICATION: становится хуже, второй косяк или непонимание собеседника. RED или YELLOW.
  Beat 3 — TURNING POINT: герой осознаёт ошибку / собеседник реагирует. YELLOW (комично) или RED.
  Beat 4 — FIX / NATIVE WAY: правильная фраза как сказал бы native. GREEN.
  Beat 5 (optional) — VICTORY: герой использует выученное, всё получается. GREEN.

🎯 EACH SLIDE FORMAT:
- context: Russian, 4-8 words — что происходит ИМЕННО В ЭТОТ МОМЕНТ истории.
  ❌ BAD (each says "POV: первое свидание"): не двигает сюжет
  ✅ GOOD (each is a different beat):
     1. "POV: ты заходишь в кафе на свидание"
     2. "официант подходит — ты говоришь"
     3. "она смотрит на тебя странно"
     4. "ты понимаешь свою ошибку"
     5. "пробуешь снова — как native"
- line_en: English phrase the character says in THIS beat (max 6-8 words). Real spoken English.
- reaction: Russian — что произошло после фразы / что не так / почему cringe / как звучит правильно.
- color: GREEN если line_en правильный, RED если типичная русская ошибка, YELLOW для cringe/funny moment.

📚 TOPIC FOCUS:
- Theme each video around ONE situation: dating / job interview / restaurant / airport / shopping / texting friends.
- The MISTAKES highlighted are real Russian-speaker patterns (literal translations, false friends, wrong prepositions).
- The FIX shows the natural English version.
- Viewer должен ВЫНЕСТИ конкретную фразу-урок в финале.

LANGUAGE: context + reaction = Russian. line_en = ENGLISH. TTS + caption = Russian.\
"""


# Topic pool — only categories proven to perform in our niche.
# Grouped so weekly batches can diversify across categories.
_RANDOM_TOPICS = [
    # ── False Friends (TOP category)
    "ACTUAL vs АКТУАЛЬНЫЙ — самая частая ошибка",
    "MAGAZINE ≠ магазин — что это на самом деле",
    "FABRIC ≠ фабрика — типичная ловушка",
    "ACCURATE vs АККУРАТНЫЙ — false friend",
    "SYMPATHY ≠ симпатия — англичане удивятся",
    "INTELLIGENT vs ИНТЕЛЛИГЕНТНЫЙ — разница",
    "BISCUIT ≠ бисквит — что заказать в кафе",
    # ── Silent letters
    "Silent B — почему debt, doubt, subtle?",
    "Silent K — knight, know, knife",
    "Silent G — gnome, gnaw, foreign",
    "Silent letters topic — 5 примеров",
    # ── Phrasal verbs (high engagement)
    "GET UP, GET ON, GET OVER — разница",
    "LOOK UP / LOOK OUT / LOOK AFTER",
    "BREAK UP, BREAK DOWN, BREAK INTO",
    "PUT OFF vs PUT UP WITH — разница",
    "PICK UP — 5 значений в реальной речи",
    # ── Modern slang (2026)
    "Slay, Bussin, No Cap — что это в 2026",
    "RIZZ — главное слово gen Z",
    "DELULU — что значит и когда говорят",
    "Сленг 2026: Vibe, Lit, Slaps",
    # ── Pronunciation for Russians
    "W vs V — самая частая ошибка русских",
    "TH звук — простая техника",
    "Английская R — как поставить",
    "Schwa /ə/ — секрет естественного звука",
    # ── Grammar traps
    "Present Perfect vs Past Simple — за 30 сек",
    "Will vs Going To — точное правило",
    "Conditional 1 vs 2 — простой способ запомнить",
    # ── Common confusions
    "MAKE vs DO — реальная разница",
    "SAY vs TELL vs SPEAK vs TALK",
    "BORROW vs LEND — никогда не путай",
    "DESPITE vs ALTHOUGH — точное правило",
]


def _extract_json(raw: str) -> dict:
    """Parse JSON content, tolerating markdown code fences (Anthropic often wraps)."""
    if not raw:
        raise ValueError("empty model response")
    s = raw.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else s[3:]
        if s.endswith("```"):
            s = s[:-3]
        s = s.strip()
        if s.startswith("json"):
            s = s[4:].lstrip()
    # Trim to outermost {...}
    i = s.find("{")
    j = s.rfind("}")
    if i >= 0 and j > i:
        s = s[i:j + 1]
    return json.loads(s)


def _load_api_key() -> str:
    key = os.getenv("OPENROUTER_API_KEY", "")
    if not key:
        for env_dir in [ROOT, ROOT.parent, Path.home()]:
            env_file = env_dir / ".env"
            if env_file.exists():
                for line in env_file.read_text().splitlines():
                    if line.startswith("OPENROUTER_API_KEY="):
                        key = line.split("=", 1)[1].strip().strip('"\'')
                        break
            if key:
                break
    if not key:
        raise ValueError(f"OPENROUTER_API_KEY not found. Add it to {ROOT}/.env")
    return key


async def suggest_topics_ai(n: int, api_key: str) -> list[str]:
    prompt = (
        f"Suggest {n} viral TikTok English-learning topics for Russian speakers. "
        "Each topic should be a short punchy phrase like 'EMBARRASSED vs PREGNANT' or 'Silent B words'. "
        f'Return ONLY a JSON object {{"topics": ["topic1", "topic2", ...]}} with exactly {n} items.'
    )
    last_err = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=45) as client:
                resp = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}",
                             "HTTP-Referer": "https://t.me/engspeech_bot"},
                    json={
                        "model": "anthropic/claude-sonnet-4.5",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 1.0,
                        "max_tokens": 1024,
                    },
                )
                resp.raise_for_status()
            payload = resp.json()
            raw = (payload.get("choices") or [{}])[0].get("message", {}).get("content")
            if not raw:
                last_err = f"empty content (finish_reason={payload.get('choices', [{}])[0].get('finish_reason')})"
                continue
            data = _extract_json(raw)
            if isinstance(data, list):
                topics = data
            else:
                topics = next((v for v in data.values() if isinstance(v, list)), [])
            topics = [t for t in topics if isinstance(t, str) and t.strip()]
            if len(topics) >= 1:
                return topics[:n]
            last_err = "no usable topics in response"
        except Exception as e:
            last_err = str(e)
    # Fallback: pick from hardcoded pool
    print(f"⚠ AI topic generation failed ({last_err}). Falling back to local pool.")
    pool = _RANDOM_TOPICS.copy()
    random.shuffle(pool)
    return pool[:n]


_FORMAT_PROMPTS = {
    "standard": _AI_SYSTEM       + _STRATEGY_BLOCK,
    "split":    _AI_SYSTEM_SPLIT + _STRATEGY_BLOCK,
    "hot_take": _AI_SYSTEM_HOT   + _STRATEGY_BLOCK,
    "quiz":     _AI_SYSTEM_QUIZ  + _STRATEGY_BLOCK,
    "dict":     _AI_SYSTEM_DICT  + _STRATEGY_BLOCK,
    "pov":      _AI_SYSTEM_POV   + _STRATEGY_BLOCK,
}


def _build_line(ln: dict, default_color: str = "WHITE"):
    """Build Line from dict {text, style, color}. Used in both formats."""
    import re as _re
    text = _re.sub(r'[\U00010000-\U0010ffff\U00002600-\U000027BF\U0001F300-\U0001FAFF]', '', ln.get("text", "")).strip()
    color = COLOR_MAP.get(ln.get("color", default_color), WHITE)
    style = ln.get("style", "M")
    # Use slightly smaller fonts for split mode (handled by caller via override map)
    builder = {"T": _T, "B": _B, "M": _M, "S": _S}.get(style, _M)
    if style == "G":
        return _G()
    return builder(text, color)


def _build_split_line(ln: dict):
    """Smaller fonts for split columns."""
    import re as _re
    text = _re.sub(r'[\U00010000-\U0010ffff\U00002600-\U000027BF\U0001F300-\U0001FAFF]', '', ln.get("text", "")).strip()
    color = COLOR_MAP.get(ln.get("color", "WHITE"), WHITE)
    style = ln.get("style", "B")
    if style == "B":
        return Line(text, color, 72, bold=True)
    if style == "M":
        return Line(text, color, 46)
    if style == "S":
        return Line(text, color, 36)
    return Line(text, color, 46)


async def generate_post_ai(topic: str, api_key: str, fmt: str = "standard") -> Post:
    system_prompt = _FORMAT_PROMPTS.get(fmt, _AI_SYSTEM)
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}",
                     "HTTP-Referer": "https://t.me/engspeech_bot"},
            json={
                "model": "anthropic/claude-sonnet-4.5",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": f"Topic: {topic}\n\nReturn ONLY the JSON object. No prose, no markdown fences."},
                ],
                "temperature": 0.9,
                "max_tokens": 4096,
            },
        )
        resp.raise_for_status()

    d = _extract_json(resp.json()["choices"][0]["message"]["content"])

    def _strip_emoji(s: str) -> str:
        import re
        return re.sub(r'[\U00010000-\U0010ffff\U00002600-\U000027BF\U0001F300-\U0001FAFF]', '', s).strip()

    slides = []
    if fmt == "split":
        for sd in d["slides"]:
            slides.append(Slide(
                lines=[],
                duration=float(sd.get("duration", 3.0)),
                is_split=True,
                left_title=_strip_emoji(sd.get("left_title", "")),
                right_title=_strip_emoji(sd.get("right_title", "")),
                left_lines=[_build_split_line(ln) for ln in (sd.get("left_lines") or [])],
                right_lines=[_build_split_line(ln) for ln in (sd.get("right_lines") or [])],
            ))
        return Post(
            tag       = d["tag"],
            tag_color = COLOR_MAP.get(d.get("tag_color", "BLUE"), BLUE),
            slides    = slides,
            tts       = d["tts"],
            slug      = d.get("slug", "post"),
            caption   = d.get("caption", ""),
            hashtags  = d.get("hashtags", ""),
            format    = "split",
        )

    if fmt == "quiz":
        quizzes_in = d.get("quizzes", [])[:6]
        for q in quizzes_in:
            question   = _strip_emoji(q.get("question", ""))
            options    = q.get("options", [])
            options    = [{"letter": o.get("letter", "A"),
                           "text":   _strip_emoji(o.get("text", "")),
                           "correct": bool(o.get("correct"))}
                          for o in options[:3]]
            # ensure exactly one correct
            if not any(o["correct"] for o in options) and options:
                options[0]["correct"] = True
            explanation = _strip_emoji(q.get("explanation", ""))
            # Slide 1: question + options idle
            slides.append(Slide(
                kind="quiz_question", duration=3.0,
                data={"question": question, "options": options},
            ))
            # Slide 2: countdown timer
            slides.append(Slide(
                kind="quiz_timer", duration=3.0,
                data={"question": question, "seconds": 3},
            ))
            # Slide 3: reveal
            slides.append(Slide(
                kind="quiz_reveal", duration=3.6,
                data={"question": question, "options": options,
                      "explanation": explanation},
            ))
        # Final CTA slide — "сколько угадал? пиши в комментах"
        if quizzes_in:
            slides.append(Slide(
                kind="quiz_cta", duration=3.6,
                data={"count": len(quizzes_in)},
            ))
        return Post(
            tag       = d.get("tag", "🎯 КВИЗ"),
            tag_color = COLOR_MAP.get(d.get("tag_color", "PURPLE"), PURPLE),
            slides    = slides,
            tts       = d.get("tts", ""),
            slug      = d.get("slug", "quiz"),
            caption   = d.get("caption", ""),
            hashtags  = d.get("hashtags", ""),
            format    = "quiz",
        )

    if fmt == "dict":
        for e in d.get("entries", [])[:4]:
            slides.append(Slide(
                kind="dict", duration=3.2,
                data={
                    "word":         _strip_emoji(e.get("word", "")),
                    "ipa":          e.get("ipa", ""),
                    "pos":          _strip_emoji(e.get("pos", "")),
                    "meanings":     [_strip_emoji(m) for m in e.get("meanings", [])],
                    "example":      _strip_emoji(e.get("example", "")),
                    "note":         _strip_emoji(e.get("note", "")),
                    "russian_hook": _strip_emoji(e.get("russian_hook", "")),
                },
            ))
        return Post(
            tag       = d.get("tag", "📖 СЛОВАРЬ"),
            tag_color = COLOR_MAP.get(d.get("tag_color", "RED"), RED),
            slides    = slides,
            tts       = d.get("tts", ""),
            slug      = d.get("slug", "dict"),
            caption   = d.get("caption", ""),
            hashtags  = d.get("hashtags", ""),
            format    = "dict",
        )

    if fmt == "pov":
        for s in d.get("scenes", [])[:5]:
            slides.append(Slide(
                kind="pov", duration=3.0,
                data={
                    "context":  _strip_emoji(s.get("context", "")),
                    "line_en":  _strip_emoji(s.get("line_en", "")),
                    "reaction": _strip_emoji(s.get("reaction", "")),
                    "color":    s.get("color", "YELLOW"),
                },
            ))
        return Post(
            tag       = d.get("tag", "🎬 POV"),
            tag_color = COLOR_MAP.get(d.get("tag_color", "YELLOW"), YELLOW),
            slides    = slides,
            tts       = d.get("tts", ""),
            slug      = d.get("slug", "pov"),
            caption   = d.get("caption", ""),
            hashtags  = d.get("hashtags", ""),
            format    = "pov",
        )

    # Standard / Hot Take share the same slide structure
    _STYLE = {"T": _T, "B": _B, "M": _M, "S": _S}
    for sd in d["slides"]:
        lines = []
        for ln in sd["lines"]:
            style = ln.get("style", "M")
            text  = _strip_emoji(ln.get("text", ""))
            color = COLOR_MAP.get(ln.get("color", "WHITE"), WHITE)
            if style == "G":
                lines.append(_G())
            else:
                lines.append(_STYLE.get(style, _M)(text, color))
        slides.append(Slide(lines, float(sd.get("duration", 2.8))))

    return Post(
        tag       = d["tag"],
        tag_color = COLOR_MAP.get(d.get("tag_color", "BLUE"), BLUE),
        slides    = slides,
        tts       = d["tts"],
        slug      = d.get("slug", "post"),
        caption   = d.get("caption", ""),
        hashtags  = d.get("hashtags", ""),
        format    = fmt,
    )


# ── Output ─────────────────────────────────────────────────────────────────────

def _save_caption(folder: Path, post: Post) -> None:
    body = post.caption or ""
    if post.hashtags and post.hashtags not in body:
        body = f"{body}\n\n{post.hashtags}".strip()
    if "@engspeechtg" not in body:
        body += "\n\n@engspeechtg"
    (folder / "caption.txt").write_text(body, encoding="utf-8")


async def _render(post: Post, folder_name: str) -> None:
    folder = OUT_DIR / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    await generate_video(post, folder / "video.mp4")
    _save_caption(folder, post)
    print(f"  Caption → {folder}/caption.txt")


# ── CLI ────────────────────────────────────────────────────────────────────────

# Weighted format distribution per the strategy doc:
# 40% standard, 40% split, ~3% hot_take (≈ 1 per week of 28 videos).
# For small batches we cap hot_take at most 1.
_FORMAT_WEIGHTS = {
    "standard": 0.26,
    "split":    0.22,
    "quiz":     0.18,
    "dict":     0.16,
    "pov":      0.12,
    "hot_take": 0.06,
}


def _pick_format_for_batch(n: int) -> list[str]:
    """Distribute formats according to strategy weights — proportional cap on hot_take."""
    items   = list(_FORMAT_WEIGHTS.items())
    formats: list[str] = []
    n_hot   = 0
    hot_cap = max(1, n // 7)
    cum: list[tuple[str, float]] = []
    acc = 0.0
    for k, v in items:
        acc += v
        cum.append((k, acc))
    for _ in range(n):
        r = random.random() * acc
        picked = items[-1][0]
        for k, c in cum:
            if r < c:
                picked = k
                break
        if picked == "hot_take" and n_hot >= hot_cap:
            picked = random.choice(["standard", "split", "quiz", "dict", "pov"])
        if picked == "hot_take":
            n_hot += 1
        formats.append(picked)
    return formats


# Weekly content plan per the strategy doc:
# 3 split + 3 standard + 1 hot_take, with format spread across the week.
_WEEKLY_PLAN = [
    ("split",    "MON"),
    ("standard", "TUE"),
    ("split",    "WED"),
    ("standard", "THU"),
    ("hot_take", "FRI"),
    ("standard", "SAT"),
    ("split",    "SUN"),
]


async def main() -> None:
    parser = argparse.ArgumentParser(description="EngSpeech TikTok video generator")
    parser.add_argument("--topic",  type=str, help='Single AI topic, e.g. "MAKE vs DO"')
    parser.add_argument("--topics", type=str, help='Comma-separated topics')
    parser.add_argument("--count",  type=int, help="Generate N random AI topics (weighted formats)")
    parser.add_argument("--format", type=str, default="weighted",
                        choices=["standard", "split", "hot_take", "quiz", "dict", "pov",
                                 "weighted", "random"],
                        help="Format. 'weighted' = strategy mix. 'random' = uniform across all.")
    parser.add_argument("--batch",  type=str, choices=["week"],
                        help="Pre-set batches: 'week' = 7 videos following weekly plan from tiktok.md")
    args = parser.parse_args()

    api_key = _load_api_key()

    # ── Topic selection
    if args.batch == "week":
        print("📅 Weekly content plan — 7 videos (3 split / 3 standard / 1 hot_take).\n")
        plan = _WEEKLY_PLAN
        print("Asking AI for 7 topics covering working categories...")
        topics = await suggest_topics_ai(7, api_key)
        topics_with_fmt = list(zip(topics, [p[0] for p in plan], [p[1] for p in plan]))
    elif args.topic:
        topics = [args.topic]
        topics_with_fmt = [(args.topic, args.format if args.format not in ("weighted", "random") else "standard", None)]
    elif args.topics:
        topics = [t.strip() for t in args.topics.split(",") if t.strip()]
        fmts = _resolve_formats(args.format, len(topics))
        topics_with_fmt = list(zip(topics, fmts, [None] * len(topics)))
    elif args.count:
        print(f"Asking AI to suggest {args.count} topics...")
        topics = await suggest_topics_ai(args.count, api_key)
        print(f"Topics: {topics}\n")
        fmts = _resolve_formats(args.format, len(topics))
        topics_with_fmt = list(zip(topics, fmts, [None] * len(topics)))
    else:
        topics = await suggest_topics_ai(1, api_key)
        topics_with_fmt = [(topics[0],
                            args.format if args.format not in ("weighted", "random")
                            else random.choice(["standard", "split", "quiz", "dict", "pov"]),
                            None)]

    print(f"Generating {len(topics_with_fmt)} video(s)...\n")
    for topic, fmt, day_tag in topics_with_fmt:
        tag = f"  ({day_tag})" if day_tag else ""
        print(f"→ [{fmt}]{tag} {topic}")
        try:
            post = await generate_post_ai(topic, api_key, fmt=fmt)
            print(f"  [{post.tag}]  slug={post.slug}")
            folder_name = f"{day_tag.lower()}_{post.slug}" if day_tag else post.slug
            await _render(post, folder_name)
        except Exception as e:
            print(f"  ✗ Error: {e}")
        print()

    print(f"Done. Output in {OUT_DIR}")


def _resolve_formats(format_arg: str, n: int) -> list[str]:
    if format_arg == "weighted":
        return _pick_format_for_batch(n)
    if format_arg == "random":
        return [random.choice(["standard", "split", "hot_take", "quiz", "dict", "pov"])
                for _ in range(n)]
    return [format_arg] * n


if __name__ == "__main__":
    asyncio.run(main())
