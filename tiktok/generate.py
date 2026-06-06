"""
TikTok viral video generator for EngSpeech.

Generates viral English learning content — bold text on gradient backgrounds.
Watermark: @engspeechtg
Output: tiktok/video/

Usage:
    python tiktok/generate.py            # random post
    python tiktok/generate.py --index 3  # specific post (1-based)
    python tiktok/generate.py --all      # all posts

Drop MP3/WAV files into tiktok/music/ for background music.
"""

import argparse
import asyncio
import os
import random
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT      = Path(__file__).parent.parent
OUT_DIR   = Path(__file__).parent / "video"
MUSIC_DIR = Path(__file__).parent / "music"
OUT_DIR.mkdir(exist_ok=True)
MUSIC_DIR.mkdir(exist_ok=True)

FONT_PATH = "/Library/Fonts/HelveticaNeue.ttc"
W, H = 1080, 1920
FPS  = 30

# Palette — text & accents
WHITE  = (255, 255, 255)
MUTED  = (160, 168, 210)       # blue-ish muted
GREEN  = (  0, 218, 128)
RED    = (255,  75,  75)
YELLOW = (255, 215,  55)
BLUE   = ( 88, 172, 255)
ORANGE = (255, 145,  55)
PURPLE = (188, 110, 255)

# EngSpeech brand colors (from logo gradient)
BRAND_LIGHT = (138, 148, 255)  # #8A94FF — top of logo gradient
BRAND       = ( 91,  91, 214)  # #5B5BD6 — main brand indigo
BRAND_DARK  = ( 52,  48, 168)  # #3430A8 — deep brand purple

# Brand background (same for all posts)
BG_TOP    = ( 8,  8, 28)       # #08081C
BG_BOTTOM = (18, 14, 62)       # #120E3E


# ── Helpers ────────────────────────────────────────────────────────────────────

def _fnt(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_PATH, size, index=1 if bold else 0)
    except Exception:
        return ImageFont.load_default()


def _gradient(top: tuple, bottom: tuple) -> Image.Image:
    t = np.linspace(0, 1, H)
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for c in range(3):
        col = (top[c] * (1 - t) + bottom[c] * t).astype(np.uint8)
        arr[:, :, c] = col[:, None]
    return Image.fromarray(arr)


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if font.getbbox(test)[2] > max_w and cur:
            lines.append(cur)
            cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines or [""]


def _ease_out(t: float) -> float:
    return 1 - (1 - min(t, 1.0)) ** 3


def _layout(slide_lines: list, max_w: int) -> list[tuple]:
    """Returns list of (line, wrapped_texts, line_h) for rendering."""
    result = []
    for ln in slide_lines:
        if not ln.text:
            result.append((ln, [], ln.size))
            continue
        f = _fnt(ln.size, ln.bold)
        bb = f.getbbox("Ag")
        lh = bb[3] - bb[1] + 20
        wrapped = _wrap(ln.text, f, max_w)
        result.append((ln, wrapped, lh))
    return result


# ── Data model ─────────────────────────────────────────────────────────────────

@dataclass
class Line:
    text:  str
    color: tuple = WHITE
    size:  int   = 52
    bold:  bool  = False


@dataclass
class Slide:
    lines:    list         # list[Line]
    duration: float = 2.5


@dataclass
class Post:
    number:     int
    tag:        str        # badge label, e.g. "СЛОВО-ЛОВУШКА"
    tag_color:  tuple
    bg_top:     tuple
    bg_bottom:  tuple
    slides:     list       # list[Slide]
    tts:        str        # voice-over script
    slug:       str = ""   # output filename slug
    caption:    str = ""   # TikTok post description
    hashtags:   str = ""   # TikTok hashtags


# ── Content helpers ────────────────────────────────────────────────────────────

def _T(t, c=WHITE):  return Line(t, c, 104, bold=True)   # hero / hook
def _B(t, c=WHITE):  return Line(t, c,  78, bold=True)   # big word
def _M(t, c=WHITE):  return Line(t, c,  54)              # body
def _S(t, c=MUTED):  return Line(t, c,  40)              # small/muted
def _G():             return Line("", WHITE, 46)          # gap


# ── Posts ──────────────────────────────────────────────────────────────────────

POSTS: list[Post] = [

    Post(
        number=1, tag="СЛОВО-ЛОВУШКА", tag_color=RED,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="embarrassed",
        slides=[
            Slide([_T("EMBARRASSED"), _G(), _M("Это НЕ «беременная»")]),
            Slide([_B("EMBARRASSED", RED), _G(),
                   _M("= стыдно / смущённо", GREEN)]),
            Slide([_M("«беременная» по-английски:", MUTED), _G(),
                   _B("PREGNANT", YELLOW)]),
            Slide([_S('"I was so embarrassed!"'), _G(),
                   _M("= Мне было так стыдно!", GREEN)]),
        ],
        tts="Слово-ловушка. Embarrassed — это не беременная. Это значит стыдно или смущённо. Беременная по-английски — pregnant.",
    ),

    Post(
        number=2, tag="ПРОИЗНОШЕНИЕ", tag_color=BLUE,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="wednesday",
        slides=[
            Slide([_T("WEDNESDAY"), _G(), _M("Как правильно произносить?")]),
            Slide([_M("Многие говорят:", MUTED), _G(),
                   _B("Вэд-нес-дэй", RED), _S("(неверно!)")]),
            Slide([_M("Правильно:", MUTED), _G(),
                   _B("ВЭНЗДИ", GREEN), _S("/ˈwɛnzdeɪ/")]),
            Slide([_S("Буква D почти не слышна"), _G(),
                   _M("Просто запомни:", MUTED), _B("ВЭНЗДИ", GREEN)]),
        ],
        tts="Как произносить Wednesday? Многие говорят Вэд-нес-дэй. Правильно: ВЭНЗДИ. Буква D почти не слышна.",
    ),

    Post(
        number=3, tag="ОШИБКА", tag_color=YELLOW,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="boring_vs_bored",
        slides=[
            Slide([_T("I AM BORING"), _G(), _M("Что это значит?")]),
            Slide([_B("I am BORING", RED), _G(),
                   _M("= Я скучный человек", MUTED),
                   _S("(ты сам — занудство)")]),
            Slide([_B("I am BORED", GREEN), _G(),
                   _M("= МНЕ скучно", GREEN),
                   _S("(тебе нечего делать)")]),
            Slide([_M("BORING", RED), _M("= скучный предмет/человек"), _G(),
                   _M("BORED", GREEN), _M("= тебе скучно")]),
        ],
        tts="Ошибка! I am boring — это не мне скучно. Это значит я скучный человек. Чтобы сказать мне скучно, говори I am bored.",
    ),

    Post(
        number=4, tag="СИНОНИМЫ", tag_color=PURPLE,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="5_ways_tired",
        slides=[
            Slide([_T("5 СПОСОБОВ"), _B("сказать «УСТАЛ»"), _G(),
                   _S("сохрани — пригодится!")]),
            Slide([_B("tired", GREEN), _M("— обычно устал")]),
            Slide([_B("exhausted", YELLOW), _M("— полностью выжат")]),
            Slide([_B("drained", BLUE), _M("— запас сил на нуле")]),
            Slide([_B("worn out", ORANGE), _M("— измотан, изношен")]),
            Slide([_B("burnt out", PURPLE), _M("— выгорел")]),
        ],
        tts="5 способов сказать устал. tired — просто устал. exhausted — полностью выжат. drained — силы на нуле. worn out — измотан. burnt out — выгорел.",
    ),

    Post(
        number=5, tag="СЛЕНГ 2024", tag_color=GREEN,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="slang_2024",
        slides=[
            Slide([_T("СЛЕНГ"), _B("который реально используют"), _G(),
                   _S("4 слова на сегодня")]),
            Slide([_B("NO CAP", GREEN), _G(),
                   _M("= без лжи, серьёзно"),
                   _S('"No cap, this is the best!"')]),
            Slide([_B("SLAY", YELLOW), _G(),
                   _M("= выглядеть крутовато"),
                   _S('"She slays every day"')]),
            Slide([_B("RIZZ", BLUE), _G(),
                   _M("= харизма, умение нравиться"),
                   _S('"He has rizz"')]),
            Slide([_B("LOWKEY", PURPLE), _G(),
                   _M("= немного, по-тихому"),
                   _S('"I lowkey love this song"')]),
        ],
        tts="Сленг 2024. No cap — без лжи, серьёзно. Slay — выглядеть крутовато. Rizz — харизма. Lowkey — немного, по-тихому.",
    ),

    Post(
        number=6, tag="СЛОВО-ЛОВУШКА", tag_color=RED,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="magazine",
        slides=[
            Slide([_T("MAGAZINE"), _G(), _M("Это НЕ «магазин»")]),
            Slide([_B("MAGAZINE", RED), _G(),
                   _M("= журнал", GREEN)]),
            Slide([_M("«магазин» по-английски:", MUTED), _G(),
                   _B("SHOP / STORE", YELLOW)]),
            Slide([_S('"She bought a magazine"'), _G(),
                   _M("= Она купила ЖУРНАЛ", GREEN),
                   _S("(не зашла в магазин!)")]),
        ],
        tts="Слово-ловушка! Magazine — это не магазин. Magazine значит журнал. Магазин по-английски — shop или store.",
    ),

    Post(
        number=7, tag="MAKE vs DO", tag_color=BLUE,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="make_vs_do",
        slides=[
            Slide([_T("MAKE vs DO"), _G(), _M("В чём разница?")]),
            Slide([_B("MAKE", YELLOW), _G(),
                   _M("= создать что-то"),
                   _S("make coffee · make a mistake · make money")]),
            Slide([_B("DO", BLUE), _G(),
                   _M("= выполнить действие"),
                   _S("do homework · do exercise · do your best")]),
            Slide([_M("Правильно:", MUTED), _G(),
                   _B("make a mistake", GREEN), _G(),
                   _B("do a mistake", RED), _S("— так не говорят!")]),
        ],
        tts="Make vs Do. Make — создать что-то. make coffee, make a mistake. Do — выполнить действие. do homework, do exercise. Правильно: make a mistake, не do a mistake.",
    ),

    Post(
        number=8, tag="ПРОИЗНОШЕНИЕ", tag_color=BLUE,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="silent_letters",
        slides=[
            Slide([_T("SILENT"), _B("LETTERS"), _G(),
                   _M("буквы которые не читаются")]),
            Slide([_B("kNIGHT", GREEN), _G(),
                   _M("k не читается"), _S("произносится: НАЙТ")]),
            Slide([_B("dEBT", YELLOW), _G(),
                   _M("b не читается"), _S("произносится: ДЕТ")]),
            Slide([_B("pSYCHOLOGY", BLUE), _G(),
                   _M("p не читается"), _S("произносится: САЙКОЛОДЖИ")]),
            Slide([_B("iSLAND", PURPLE), _G(),
                   _M("s не читается"), _S("произносится: АЙЛЕНД")]),
        ],
        tts="Буквы которые не читаются. knight — k молчит, найт. debt — b молчит, дет. psychology — p молчит. island — s молчит, айленд.",
    ),

    Post(
        number=9, tag="СИНОНИМЫ", tag_color=PURPLE,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="instead_of_very_good",
        slides=[
            Slide([_T("ХВАТИТ"), _B("говорить VERY GOOD"), _G(),
                   _S("5 лучших замен")]),
            Slide([_B("excellent", GREEN), _M("— отлично (формально)")]),
            Slide([_B("brilliant", YELLOW), _M("— блестяще (UK)")]),
            Slide([_B("outstanding", BLUE), _M("— выдающийся")]),
            Slide([_B("superb", PURPLE), _M("— превосходно")]),
            Slide([_B("top-notch", ORANGE), _M("— высший класс")]),
        ],
        tts="Хватит говорить very good. Скажи: excellent — отлично. brilliant — блестяще. outstanding — выдающийся. superb — превосходно. top-notch — высший класс.",
    ),

    Post(
        number=10, tag="ОШИБКА", tag_color=YELLOW,
        bg_top=BG_TOP, bg_bottom=BG_BOTTOM,
        slug="russian_english_mistakes",
        slides=[
            Slide([_T("ФРАЗЫ"), _B("которые звучат странно"), _G(),
                   _M("для носителей")]),
            Slide([_B("I want to eat", RED), _S("(звучит как заказ в ресторане)"), _G(),
                   _B("I'm hungry", GREEN), _S("— говори вот так")]),
            Slide([_B("How are you?", RED), _S("(шаблонно и скучно)"), _G(),
                   _B("What's up?", GREEN), _S("— живее")]),
            Slide([_B("I agree with you", RED), _S("(слишком формально)"), _G(),
                   _B("Totally! / Exactly!", GREEN), _S("— по-настоящему")]),
        ],
        tts="Фразы которые звучат не по-настоящему. I want to eat — лучше I'm hungry. How are you — замени на What's up. I agree with you — скажи Totally или Exactly.",
    ),
]


# ── Renderer ───────────────────────────────────────────────────────────────────

CONTENT_TOP = 200
CONTENT_BOT = 1650
CONTENT_W   = W - 100   # max text width

def render_frame(post: Post, slide_idx: int, progress: float) -> np.ndarray:
    img  = _gradient(post.bg_top, post.bg_bottom)
    draw = ImageDraw.Draw(img)

    # Vignette — darken edges for cinematic look
    arr = np.array(img, dtype=np.float32)
    cx, cy = W / 2, H / 2
    ys = np.arange(H)[:, None]
    xs = np.arange(W)[None, :]
    dist = np.sqrt(((xs - cx) / W) ** 2 + ((ys - cy) / H) ** 2)
    vignette = np.clip(1 - dist * 1.2, 0.35, 1.0)[:, :, None]
    arr = np.clip(arr * vignette, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)

    # Slide-in animation (slides up in first 30% of duration)
    enter  = _ease_out(min(progress * 3.5, 1.0))
    offset = int((1 - enter) * 80)

    slide   = post.slides[slide_idx]
    layout  = _layout(slide.lines, CONTENT_W)

    # Total content height
    total_h = sum(lh * len(ws) if ws else lh for _, ws, lh in layout)
    start_y = CONTENT_TOP + (CONTENT_BOT - CONTENT_TOP - total_h) // 2 + offset

    # ── Tag badge — brand blue glow border + dark fill + category text ────────
    tf   = _fnt(40, bold=True)
    tw   = tf.getbbox(post.tag)[2] + 64
    th   = 70
    tx   = (W - tw) // 2
    ty   = 90
    # Outer glow in brand color
    draw.rounded_rectangle([tx - 5, ty - 5, tx + tw + 5, ty + th + 5],
                           radius=38, fill=BRAND_DARK)
    # Badge fill: very dark indigo (slightly lighter than bg)
    badge_fill = (20, 20, 55)
    draw.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=34, fill=badge_fill)
    # Brand-color thin inner border
    draw.rounded_rectangle([tx + 2, ty + 2, tx + tw - 2, ty + th - 2],
                           radius=32, outline=BRAND_LIGHT, width=2)
    draw.text((W // 2, ty + th // 2), post.tag,
              font=tf, fill=post.tag_color, anchor="mm")

    # Brand accent line below badge
    line_y = ty + th + 18
    draw.line([(W // 2 - 60, line_y), (W // 2 + 60, line_y)],
              fill=BRAND, width=3)

    # ── Content lines ──────────────────────────────────────────────────────────
    y = start_y
    for ln, wrapped, lh in layout:
        if not wrapped:          # gap
            y += lh
            continue
        f = _fnt(ln.size, ln.bold)
        for wl in wrapped:
            draw.text((W // 2, y + lh // 2), wl, font=f, fill=ln.color, anchor="mm")
            y += lh

    # ── Footer overlay ─────────────────────────────────────────────────────────
    darker = np.clip(np.array(post.bg_bottom, dtype=int) - [12, 12, 18], 0, 255).astype(np.uint8)
    img_arr = np.array(img)
    blend   = 100   # px of gradient blend
    for fy in range(blend):
        a = fy / blend
        img_arr[CONTENT_BOT + fy] = (img_arr[CONTENT_BOT + fy] * (1 - a) + darker * a).astype(np.uint8)
    img_arr[CONTENT_BOT + blend:] = darker
    img = Image.fromarray(img_arr)
    draw = ImageDraw.Draw(img)

    # Brand accent line above watermark
    draw.line([(W // 2 - 80, H - 172), (W // 2 + 80, H - 172)],
              fill=BRAND, width=2)
    # Watermark in brand light color
    draw.text((W // 2, H - 128), "@engspeechtg",
              font=_fnt(54, bold=True), fill=BRAND_LIGHT, anchor="mm")
    draw.text((W // 2, H - 64), "новые слова каждый день",
              font=_fnt(36), fill=MUTED, anchor="mm")

    return np.array(img)


# ── TTS ────────────────────────────────────────────────────────────────────────

async def _tts(text: str, out_path: str) -> bool:
    try:
        import edge_tts
        comm = edge_tts.Communicate(text, voice="ru-RU-DmitryNeural")
        await comm.save(out_path)
        return os.path.exists(out_path) and os.path.getsize(out_path) > 0
    except Exception as e:
        print(f"  TTS error: {e}")
        return False


# ── Music ──────────────────────────────────────────────────────────────────────

def _get_music_path() -> str | None:
    files = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    return str(random.choice(files)) if files else None


# ── Video composer ─────────────────────────────────────────────────────────────

async def generate_video(post: Post, out_path: Path) -> None:
    from moviepy.editor import ImageSequenceClip, AudioFileClip, CompositeAudioClip

    frames: list[np.ndarray] = []
    for slide_idx, slide in enumerate(post.slides):
        n = int(FPS * slide.duration)
        for f in range(n):
            frames.append(render_frame(post, slide_idx, f / n))

    clip = ImageSequenceClip(frames, fps=FPS)

    # TTS
    tts_tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tts_tmp.close()
    has_tts = await _tts(post.tts, tts_tmp.name)

    audio_clips = []
    if has_tts:
        try:
            tc = AudioFileClip(tts_tmp.name)
            if tc.duration > clip.duration:
                clip = clip.set_duration(tc.duration + 0.5)
            audio_clips.append(tc.subclip(0, min(tc.duration, clip.duration)).volumex(1.0))
        except Exception as e:
            print(f"  TTS audio error: {e}")

    music_path = _get_music_path()
    if music_path:
        try:
            mc = AudioFileClip(music_path)
            if mc.duration < clip.duration:
                from moviepy.editor import concatenate_audioclips
                mc = concatenate_audioclips([mc] * (int(clip.duration / mc.duration) + 1))
            audio_clips.append(mc.subclip(0, clip.duration).volumex(0.20))
        except Exception as e:
            print(f"  Music error: {e}")

    if audio_clips:
        clip = clip.set_audio(CompositeAudioClip(audio_clips))

    clip.write_videofile(str(out_path), fps=FPS, codec="libx264",
                         audio_codec="aac", logger=None,
                         ffmpeg_params=["-crf", "22", "-preset", "fast"])

    if os.path.exists(tts_tmp.name):
        os.unlink(tts_tmp.name)

    print(f"  Saved: {out_path.name}  ({len(frames)/FPS:.1f}s)")


# ── AI post generator ──────────────────────────────────────────────────────────

_AI_SYSTEM = """\
You are a viral TikTok content creator for English language learning (Russian-speaking audience).
Given a topic, generate a punchy viral short-video script.
Return ONLY valid JSON — no markdown, no commentary:
{
  "tag": "<CATEGORY>",
  "tag_color": "<COLOR>",
  "slug": "<short_english_slug>",
  "tts": "<Russian voice-over, 2-4 sentences>",
  "caption": "<TikTok post description in Russian, 2-3 sentences, engaging, with a question or hook>",
  "hashtags": "<space-separated hashtags in Russian and English, 15-20 tags>",
  "slides": [
    {
      "lines": [
        {"text": "<TEXT>", "style": "<STYLE>", "color": "<COLOR>"}
      ],
      "duration": 2.5
    }
  ]
}
CATEGORY options (in Russian caps): СЛОВО-ЛОВУШКА, ПРОИЗНОШЕНИЕ, ОШИБКА, СИНОНИМЫ, СЛЕНГ, ГРАММАТИКА, ЛАЙФХАК
tag_color and line color options: RED, YELLOW, GREEN, BLUE, PURPLE, ORANGE, WHITE, MUTED
STYLE options: T (huge bold title), B (big bold word), M (medium body), S (small muted), G (empty gap line — no text needed)
Rules:
- 4-6 slides total
- First slide = hook (make viewer stop scrolling)
- Keep each slide to 2-4 lines max
- Use colored highlights for key words (RED for wrong, GREEN for correct, YELLOW for important)
- tts is Russian narration of the content
- caption: engaging description with emoji, ends with a question to boost comments
- hashtags: mix of #английский #учианглийский plus topic-specific tags\
"""

_COLOR_MAP = {
    "WHITE": WHITE, "GREEN": GREEN, "RED": RED, "YELLOW": YELLOW,
    "BLUE": BLUE, "PURPLE": PURPLE, "ORANGE": ORANGE, "MUTED": MUTED,
}
_STYLE_FN = {
    "T": _T, "B": _B, "M": _M, "S": _S,
}


async def generate_post_ai(topic: str) -> Post:
    import json, httpx
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    if not api_key:
        # Search for .env up the directory tree
        for env_dir in [ROOT, ROOT.parent, Path.home()]:
            env_file = env_dir / ".env"
            if env_file.exists():
                for line in env_file.read_text().splitlines():
                    if line.startswith("OPENROUTER_API_KEY="):
                        api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                        break
            if api_key:
                break
    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY not found.\n"
            f"Create {ROOT}/.env with:\n  OPENROUTER_API_KEY=sk-or-..."
        )

    async with httpx.AsyncClient(timeout=40) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}",
                     "HTTP-Referer": "https://t.me/EngSpeechBot"},
            json={
                "model": "openai/gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": _AI_SYSTEM},
                    {"role": "user",   "content": f"Topic: {topic}"},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.85,
            },
        )
        resp.raise_for_status()

    raw = resp.json()["choices"][0]["message"]["content"]
    d   = json.loads(raw)

    slides = []
    for sd in d["slides"]:
        lines = []
        for ln in sd["lines"]:
            style = ln.get("style", "M")
            text  = ln.get("text", "")
            color = _COLOR_MAP.get(ln.get("color", "WHITE"), WHITE)
            if style == "G":
                lines.append(_G())
            else:
                lines.append(_STYLE_FN.get(style, _M)(text, color))
        slides.append(Slide(lines, float(sd.get("duration", 2.5))))

    tag_color = _COLOR_MAP.get(d.get("tag_color", "BLUE"), BLUE)
    return Post(
        number=99,
        tag=d["tag"],
        tag_color=tag_color,
        bg_top=BG_TOP,
        bg_bottom=BG_BOTTOM,
        slides=slides,
        tts=d["tts"],
        slug=d.get("slug", "ai_post"),
        caption=d.get("caption", ""),
        hashtags=d.get("hashtags", ""),
    )


# ── Caption builder for hardcoded posts ────────────────────────────────────────

_BASE_TAGS = (
    "#английский #учианглийский #английскийязык #english #englishlearning "
    "#учуанглийский #английскийонлайн #englishvocabulary #englishgrammar "
    "#английскийдлярусских #изучениеанглийского"
)

_CATEGORY_TAGS = {
    "СЛОВО-ЛОВУШКА":  "#словаловушки #falsefrends #английскиеслова #ловушки",
    "ПРОИЗНОШЕНИЕ":   "#произношение #pronunciation #английскоепроизношение",
    "ОШИБКА":         "#ошибкиванглийском #englishmistakes #типичныеошибки",
    "СИНОНИМЫ":       "#синонимыанглийского #английскиесинонимы #словарныйзапас",
    "СЛЕНГ 2024":     "#английскийсленг #сленг #englishslang #modernslang",
    "MAKE vs DO":     "#английскаяграмматика #grammar #makevsdо",
    "ГРАММАТИКА":     "#английскаяграмматика #grammar #englishgrammar",
    "ЛАЙФХАК":        "#лайфхакиязык #englishhack #lifehack",
}

_CAPTION_TEMPLATES = {
    "СЛОВО-ЛОВУШКА":  "Это слово обманывает всех русских. Проверь — ты тоже так думал? Сохраняй, чтобы не забыть!",
    "ПРОИЗНОШЕНИЕ":   "Ты произносишь это неправильно. Без обид — большинство так говорит. Посмотри как правильно!",
    "ОШИБКА":         "Эту ошибку делают почти все русские. Ты тоже? Расскажи в комментах!",
    "СИНОНИМЫ":       "Перестань повторять одно и то же слово — вот что говорят носители. Какое нравится больше?",
    "СЛЕНГ 2024":     "Этот сленг реально используют прямо сейчас. Какое слово уже знал — пиши в комменты!",
    "MAKE vs DO":     "Эти два слова путают почти все. Запомни раз и навсегда — это проще чем кажется!",
    "ГРАММАТИКА":     "Маленькое правило которое меняет всё. Сохраняй себе — пригодится!",
    "ЛАЙФХАК":        "Этот лайфхак сэкономит тебе часы учёбы. Подписывайся — таких лайфхаков ещё много!",
}


def _build_caption(post: Post) -> str:
    cat    = post.tag
    desc   = _CAPTION_TEMPLATES.get(cat, "Полезно для всех кто учит английский. Сохрани и поделись!")
    extra  = _CATEGORY_TAGS.get(cat, "")
    tags   = f"{_BASE_TAGS} {extra}".strip()
    return f"{desc}\n\n{tags}\n\n@engspeechtg"


# ── Output: folder with video + caption ────────────────────────────────────────

def _save_caption(folder: Path, post: Post) -> None:
    caption  = post.caption  or _build_caption(post)
    hashtags = post.hashtags or ""
    body = caption
    if hashtags and hashtags not in caption:
        body = f"{caption}\n\n{hashtags}" if caption else hashtags
    if "@engspeechtg" not in body:
        body += "\n\n@engspeechtg"
    (folder / "caption.txt").write_text(body, encoding="utf-8")


async def _generate_to_folder(post: Post, folder_name: str) -> None:
    folder = OUT_DIR / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    await generate_video(post, folder / "video.mp4")
    _save_caption(folder, post)
    print(f"  Caption: {folder}/caption.txt")


# ── CLI ────────────────────────────────────────────────────────────────────────

async def main() -> None:
    parser = argparse.ArgumentParser(description="EngSpeech TikTok video generator")
    parser.add_argument("--index", type=int,  help="Hardcoded post number (1-based)")
    parser.add_argument("--all",   action="store_true", help="Generate all hardcoded posts")
    parser.add_argument("--topic", type=str,  help='Generate via AI, e.g. --topic "POSTPONE vs DELAY"')
    args = parser.parse_args()

    if args.topic:
        print(f"Asking AI about: {args.topic} ...")
        post = await generate_post_ai(args.topic)
        print(f"Generating: [{post.tag}]")
        await _generate_to_folder(post, f"ai_{post.slug}")
        return

    if args.all:
        targets = POSTS
    elif args.index:
        idx = args.index - 1
        if not 0 <= idx < len(POSTS):
            print(f"Index out of range (1-{len(POSTS)})")
            return
        targets = [POSTS[idx]]
    else:
        targets = [random.choice(POSTS)]

    for post in targets:
        slug = post.slug or post.tag.lower().replace(" ", "_")
        await _generate_to_folder(post, f"post_{post.number:02d}_{slug}")

    print(f"\nDone. Output in {OUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
