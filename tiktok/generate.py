"""
TikTok video generator for EngSpeech.

Reads posts from tg_chanel.md, picks one, simulates a Telegram chat demo,
adds TTS voiceover + background music, exports 1080x1920 MP4 to tiktok/video/.

Usage:
    python tiktok/generate.py            # random post
    python tiktok/generate.py --index 3  # specific post (1-based)
    python tiktok/generate.py --all      # all posts

Music: drop MP3/WAV files into tiktok/music/ — one is picked randomly each time.
       If folder is empty, a generated ambient track is used instead.
"""

import argparse
import asyncio
import math
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ── Paths ──────────────────────────────────────────────────────────────────────

ROOT      = Path(__file__).parent.parent
OUT_DIR   = Path(__file__).parent / "video"
MUSIC_DIR = Path(__file__).parent / "music"
OUT_DIR.mkdir(exist_ok=True)
MUSIC_DIR.mkdir(exist_ok=True)

FONT_PATH = "/Library/Fonts/HelveticaNeue.ttc"

# ── Palette (Telegram dark) ────────────────────────────────────────────────────

BG          = (23, 33, 43)      # #17212B  Telegram dark bg
HEADER_BG   = (23, 33, 43)      # same
INPUT_BG    = (14, 22, 33)      # #0E1621  input field
USER_BUBBLE = (43, 82, 120)     # #2B5278  outgoing message
BOT_BUBBLE  = (24, 37, 51)      # #182533  incoming message
TEXT_WHITE  = (245, 245, 245)   # #F5F5F5
TEXT_MUTED  = (109, 132, 150)   # #6D8496
SEPARATOR   = (30, 46, 62)      # divider lines
BRAND       = (82, 136, 193)    # #5288C1  Telegram blue
CHECKMARK   = (124, 179, 234)   # read receipt color

STATUS_H = 56     # status bar height
NAV_H    = 114    # navigation bar height
TOP_H    = STATUS_H + NAV_H   # 170
FOOTER_H = 118    # input bar height

W, H = 1080, 1920

# ── Emoji stripper ─────────────────────────────────────────────────────────────

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F000-\U0001F02F"
    "\U0001F0A0-\U0001F0FF"
    "\U00002702-\U000027B0"
    "‍️"
    "]",
    flags=re.UNICODE,
)

def _strip_emoji(text: str) -> str:
    return _EMOJI_RE.sub("", text).strip()


# ── Fonts ──────────────────────────────────────────────────────────────────────

def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_PATH, size, index=1 if bold else 0)
    except Exception:
        return ImageFont.load_default()


# ── Post parser ────────────────────────────────────────────────────────────────

@dataclass
class Post:
    number: int
    title: str
    category: str
    raw: str
    tts_script: str


def _parse_posts(md_path: Path) -> list[Post]:
    text = md_path.read_text(encoding="utf-8")
    posts = []
    pattern = re.compile(r"### Пост (\d+) — (.+?)\n```\n(.*?)```", re.DOTALL)

    for m in pattern.finditer(text):
        num   = int(m.group(1))
        title = m.group(2).strip()
        raw   = m.group(3).strip()

        if "Слово" in title or "Фраза" in title:
            cat = "word"
        elif "Ошибк" in title:
            cat = "error"
        elif "Slang" in title:
            cat = "slang"
        elif "quiz" in title.lower() or "Quiz" in title:
            cat = "quiz"
        else:
            cat = "usecase"

        tts = re.sub(r"\*\*(.+?)\*\*", r"\1", raw)
        tts = re.sub(r"__(.+?)__", r"\1", tts)
        tts = re.sub(r"_(.+?)_", r"\1", tts)
        tts = _strip_emoji(tts)
        tts = re.sub(r"Практикуйся в @\w+", "", tts)
        tts = re.sub(r"\n{3,}", "\n\n", tts).strip()
        paras = [p.strip() for p in tts.split("\n\n") if p.strip()]
        tts = "  ".join(paras[:3])

        posts.append(Post(num, title, cat, raw, tts))

    return posts


# ── Chat content builder ───────────────────────────────────────────────────────

def _clean(text: str) -> str:
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    t = re.sub(r"__(.+?)__", r"\1", t)
    t = re.sub(r"_(.+?)_", r"\1", t)
    t = _strip_emoji(t)
    return t.strip()


def _first_block(raw: str, n_lines: int = 4) -> str:
    lines = [_clean(l) for l in raw.split("\n") if _clean(l)]
    return "\n".join(lines[:n_lines])


def _examples(raw: str) -> str:
    lines = []
    for line in raw.split("\n"):
        if "💬" in line or "__" in line:
            c = _clean(line)
            if c:
                lines.append(c)
    return "\n".join(lines[:2]) or _first_block(raw, 2)


def _error_block(raw: str) -> str:
    lines = []
    for line in raw.split("\n"):
        if "❌" in line or "✅" in line:
            lines.append(_clean(line))
    return "\n".join(lines[:4]) or _first_block(raw, 4)


def _chat_lines(post: Post) -> list[tuple[str, str]]:
    if post.category == "word":
        m = re.search(r"\*\*(\w[\w\s]+)\*\*", post.raw)
        word = m.group(1) if m else "this word"
        return [
            ("user", f'What does "{word}" mean?'),
            ("bot",  _first_block(post.raw)),
            ("user", "Give me an example?"),
            ("bot",  _examples(post.raw)),
        ]
    elif post.category == "error":
        return [
            ("user", "Check my English please"),
            ("bot",  _error_block(post.raw)),
            ("user", "Got it! Thank you"),
            ("bot",  "Great! You won't forget this now"),
        ]
    elif post.category == "slang":
        m = re.search(r'\*\*"?(.+?)"?\*\*', post.raw)
        word = m.group(1) if m else "slang"
        return [
            ("user", f'What does "{word}" mean?'),
            ("bot",  _first_block(post.raw)),
        ]
    else:
        return [
            ("user", "Tell me about this English topic"),
            ("bot",  _first_block(post.raw)),
        ]


# ── Frame renderer ─────────────────────────────────────────────────────────────

def _rounded_rect(draw: ImageDraw.ImageDraw, xy, r: int, fill) -> None:
    draw.rounded_rectangle(xy, radius=r, fill=fill)


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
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
    return lines


def _draw_check(draw: ImageDraw.ImageDraw, x: int, y: int, color, w: int = 3) -> None:
    """Draw a single check mark (✓) with tip at (x, y)."""
    draw.line([(x - 10, y - 5), (x - 4, y + 2), (x + 8, y - 10)], fill=color, width=w)


def _draw_double_check(draw: ImageDraw.ImageDraw, rx: int, y: int, color) -> None:
    """Draw ✓✓ read receipt, right-aligned at rx."""
    _draw_check(draw, rx - 2,  y, color)
    _draw_check(draw, rx - 14, y, color)


def _draw_signal(draw: ImageDraw.ImageDraw, x: int, cy: int) -> None:
    for i, h in enumerate([10, 16, 22]):
        bx = x + i * 14
        draw.rectangle([bx, cy - h // 2, bx + 9, cy + h // 2], fill=TEXT_WHITE)


def _draw_battery(draw: ImageDraw.ImageDraw, x: int, cy: int) -> None:
    draw.rounded_rectangle([x, cy - 11, x + 44, cy + 11], radius=3, outline=TEXT_WHITE, width=2)
    draw.rectangle([x + 44, cy - 5, x + 48, cy + 5], fill=TEXT_WHITE)
    draw.rectangle([x + 3, cy - 8, x + 30, cy + 8], fill=TEXT_WHITE)


def _draw_back_arrow(draw: ImageDraw.ImageDraw, x: int, cy: int) -> None:
    s = 22
    pts = [(x + s, cy - s), (x, cy), (x + s, cy + s)]
    draw.line([pts[0], pts[1]], fill=BRAND, width=5)
    draw.line([pts[1], pts[2]], fill=BRAND, width=5)


def render_frame(messages: list[tuple[str, str, bool]], progress: float) -> np.ndarray:
    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # ── Status bar ─────────────────────────────────────────────────────────────
    SCY = STATUS_H // 2  # center y of status bar
    draw.text((W // 2, SCY), "14:14", font=_font(30, bold=True), fill=TEXT_WHITE, anchor="mm")
    _draw_signal(draw, W - 170, SCY)
    _draw_battery(draw, W - 106, SCY)

    # ── Navigation header ──────────────────────────────────────────────────────
    NAV_Y = STATUS_H
    NAV_CY = NAV_Y + NAV_H // 2
    draw.line([0, NAV_Y + NAV_H, W, NAV_Y + NAV_H], fill=SEPARATOR, width=1)

    # Back arrow
    _draw_back_arrow(draw, 28, NAV_CY)

    # Avatar circle
    AV_R  = 48
    AV_CX = 120
    draw.ellipse([AV_CX - AV_R, NAV_CY - AV_R, AV_CX + AV_R, NAV_CY + AV_R], fill=BRAND)
    draw.text((AV_CX, NAV_CY), "E", font=_font(44, bold=True), fill=TEXT_WHITE, anchor="mm")

    # Name + bot label
    NX = AV_CX + AV_R + 20
    draw.text((NX, NAV_Y + 26), "EngSpeech", font=_font(40, bold=True), fill=TEXT_WHITE)
    draw.text((NX, NAV_Y + 74), "бот", font=_font(30), fill=TEXT_MUTED)

    # Right side: three dots menu (drawn as 3 circles)
    for i in range(3):
        dy = NAV_CY - 18 + i * 18
        draw.ellipse([W - 50, dy - 5, W - 40, dy + 5], fill=TEXT_MUTED)

    # ── Messages ───────────────────────────────────────────────────────────────
    CHAT_START = TOP_H + 24
    CHAT_END   = H - FOOTER_H

    pad_x      = 24
    bubble_max = int(W * 0.76)
    bpad_x, bpad_y = 24, 16
    y = CHAT_START

    for sender, text, typing in messages:
        is_user = sender == "user"
        fill    = USER_BUBBLE if is_user else BOT_BUBBLE
        font    = _font(34)

        if typing:
            bub_w, bub_h = 126, 62
            bx1 = pad_x
            _rounded_rect(draw, [bx1, y, bx1 + bub_w, y + bub_h], r=20, fill=fill)
            # tail
            draw.polygon([(bx1 + 2, y + bub_h - 4), (bx1 - 14, y + bub_h + 8),
                          (bx1 + 20, y + bub_h)], fill=fill)
            for i in range(3):
                alpha = abs(math.sin((progress * 3 + i * 0.7) * math.pi))
                c = int(90 + 140 * alpha)
                dx = bx1 + 22 + i * 34
                dy_c = y + bub_h // 2
                draw.ellipse([dx - 8, dy_c - 8, dx + 8, dy_c + 8], fill=(c, c, c))
            y += bub_h + 20
            continue

        max_tw = bubble_max - bpad_x * 2
        all_lines: list[str] = []
        for para in text.split("\n"):
            wrapped = _wrap_text(para, font, max_tw)
            all_lines.extend(wrapped or [""])

        lh      = font.getbbox("Ag")[3] - font.getbbox("Ag")[1] + 8
        text_h  = max(1, len(all_lines)) * lh
        time_h  = 32
        bub_h   = text_h + bpad_y * 2 + time_h
        text_ws = [font.getbbox(ln)[2] for ln in all_lines if ln]
        bub_w   = min(bubble_max, max(200, (max(text_ws) if text_ws else 180) + bpad_x * 2))

        if is_user:
            bx1 = W - pad_x - bub_w
            bx2 = W - pad_x
        else:
            bx1 = pad_x
            bx2 = pad_x + bub_w

        by1, by2 = y, y + bub_h
        _rounded_rect(draw, [bx1, by1, bx2, by2], r=20, fill=fill)

        # Bubble tail
        if is_user:
            draw.polygon([(bx2 - 2, by2 - 6), (bx2 + 14, by2 + 8), (bx2 - 18, by2)],
                         fill=fill)
        else:
            draw.polygon([(bx1 + 2, by2 - 6), (bx1 - 14, by2 + 8), (bx1 + 18, by2)],
                         fill=fill)

        # Text lines
        ty = by1 + bpad_y
        for line in all_lines:
            if line:
                draw.text((bx1 + bpad_x, ty), line, font=font, fill=TEXT_WHITE)
            ty += lh

        # Timestamp (+ read checkmarks for user)
        time_label = "14:14"
        draw.text((bx2 - bpad_x - (40 if is_user else 0), by2 - 24),
                  time_label, font=_font(24), fill=TEXT_MUTED, anchor="ls")
        if is_user:
            _draw_double_check(draw, bx2 - bpad_x - 2, by2 - 18, CHECKMARK)

        y = by2 + 20
        if y > CHAT_END - 60:
            break

    # ── Input bar ──────────────────────────────────────────────────────────────
    draw.rectangle([0, CHAT_END, W, H], fill=HEADER_BG)
    draw.line([0, CHAT_END, W, CHAT_END], fill=SEPARATOR, width=1)

    IF_PAD = 16
    IF_Y1  = CHAT_END + IF_PAD
    IF_Y2  = H - IF_PAD
    IF_R   = (IF_Y2 - IF_Y1) // 2

    # Attach (+) button
    ATT_CX = 50
    ATT_CY = (IF_Y1 + IF_Y2) // 2
    draw.line([ATT_CX - 18, ATT_CY, ATT_CX + 18, ATT_CY], fill=TEXT_MUTED, width=4)
    draw.line([ATT_CX, ATT_CY - 18, ATT_CX, ATT_CY + 18], fill=TEXT_MUTED, width=4)

    # Input field
    IF_X1, IF_X2 = 90, W - 90
    draw.rounded_rectangle([IF_X1, IF_Y1, IF_X2, IF_Y2], radius=IF_R, fill=INPUT_BG)
    draw.text((IF_X1 + 28, ATT_CY), "Написать...", font=_font(32),
              fill=TEXT_MUTED, anchor="lm")

    # Mic button (circle)
    MIC_CX = W - 50
    draw.ellipse([MIC_CX - 28, ATT_CY - 28, MIC_CX + 28, ATT_CY + 28], fill=BRAND)
    draw.rectangle([MIC_CX - 7, ATT_CY - 14, MIC_CX + 7, ATT_CY + 6], fill=TEXT_WHITE,
                   )
    draw.ellipse([MIC_CX - 12, ATT_CY + 2, MIC_CX + 12, ATT_CY + 18], outline=TEXT_WHITE, width=3)
    draw.line([MIC_CX, ATT_CY + 18, MIC_CX, ATT_CY + 26], fill=TEXT_WHITE, width=3)

    # Watermark — subtle above input
    draw.text((W // 2, CHAT_END - 22), "@EngSpeechBot", font=_font(28, bold=True),
              fill=(55, 75, 95), anchor="mm")

    return np.array(img)


def _get_music_path() -> str | None:
    """Returns a random track from tiktok/music/, or None if folder is empty."""
    music_files = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    if not music_files:
        return None
    import random
    return str(random.choice(music_files))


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


# ── Video composer ─────────────────────────────────────────────────────────────

async def generate_video(post: Post, out_path: Path) -> None:
    from moviepy.editor import ImageSequenceClip, AudioFileClip, CompositeAudioClip

    chat_lines = _chat_lines(post)
    fps = 30

    # Build timeline
    timeline: list[tuple[float, list]] = []
    t = 1.0
    shown: list = []

    for sender, text in chat_lines:
        if sender == "bot":
            typing_dur = min(2.5, len(text) * 0.015 + 0.8)
            timeline.append((t, shown + [(sender, text, True)]))
            t += typing_dur
        else:
            t += 0.4
        shown = shown + [(sender, text, False)]
        timeline.append((t, list(shown)))
        t += max(2.0, len(text) * 0.04)

    total_duration = t + 1.5

    # Render frames
    frames, tl_idx, current_msgs = [], 0, []
    for ft in np.arange(0, total_duration, 1 / fps):
        while tl_idx < len(timeline) and timeline[tl_idx][0] <= ft:
            current_msgs = timeline[tl_idx][1]
            tl_idx += 1
        frames.append(render_frame(current_msgs, ft % 1.0))

    clip = ImageSequenceClip(frames, fps=fps)

    # TTS
    tts_tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tts_tmp.close()
    has_tts = await _tts(post.tts_script[:600], tts_tmp.name)

    # Music
    music_path = _get_music_path()
    music_is_tmp = False

    audio_clips = []

    if has_tts:
        try:
            tts_clip = AudioFileClip(tts_tmp.name)
            if tts_clip.duration > clip.duration:
                clip = clip.set_duration(tts_clip.duration + 1)
                total_duration = clip.duration
            tts_clip = tts_clip.subclip(0, min(tts_clip.duration, clip.duration))
            tts_clip = tts_clip.volumex(1.0)
            audio_clips.append(tts_clip)
        except Exception as e:
            print(f"  TTS audio error: {e}")

    if music_path:
        try:
            music_clip = AudioFileClip(music_path)
            # Loop if shorter than video
            if music_clip.duration < clip.duration:
                loops = int(clip.duration / music_clip.duration) + 1
                from moviepy.editor import concatenate_audioclips
                music_clip = concatenate_audioclips([music_clip] * loops)
            music_clip = music_clip.subclip(0, clip.duration)
            music_clip = music_clip.volumex(0.18)  # quiet background
            audio_clips.append(music_clip)
        except Exception as e:
            print(f"  Music error: {e}")

    if audio_clips:
        mixed = CompositeAudioClip(audio_clips)
        clip = clip.set_audio(mixed)

    clip.write_videofile(
        str(out_path),
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        logger=None,
        ffmpeg_params=["-crf", "23", "-preset", "fast"],
    )

    if os.path.exists(tts_tmp.name):
        os.unlink(tts_tmp.name)

    print(f"  Saved: {out_path.name}  ({total_duration:.1f}s)")


# ── CLI ────────────────────────────────────────────────────────────────────────

async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    md_path = ROOT / "tg_chanel.md"
    posts = _parse_posts(md_path)
    if not posts:
        print("No posts found in tg_chanel.md")
        return

    if args.all:
        targets = posts
    elif args.index > 0:
        matches = [p for p in posts if p.number == args.index]
        if not matches:
            print(f"Post {args.index} not found")
            return
        targets = matches
    else:
        import random
        targets = [random.choice(posts)]

    for post in targets:
        slug = re.sub(r"[^\w]", "_", post.title)[:40].strip("_")
        out = OUT_DIR / f"post_{post.number:02d}_{slug}.mp4"
        print(f"Generating post {post.number}: {post.title}")
        await generate_video(post, out)

    print(f"\nDone. Videos in {OUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
