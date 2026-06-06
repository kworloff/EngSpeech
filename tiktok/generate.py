"""
TikTok video generator for EngSpeech.

Reads posts from tg_chanel.md, picks one, simulates a Telegram chat demo,
adds TTS voiceover, exports 1080x1920 MP4 to tiktok/video/.

Usage:
    python tiktok/generate.py            # random post
    python tiktok/generate.py --index 3  # specific post (1-based)
    python tiktok/generate.py --all      # all posts
"""

import argparse
import asyncio
import os
import re
import subprocess
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ── Paths ──────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
OUT_DIR = Path(__file__).parent / "video"
OUT_DIR.mkdir(exist_ok=True)

FONT_REG  = "/Library/Fonts/HelveticaNeue.ttc"
FONT_BOLD = "/Library/Fonts/HelveticaNeue.ttc"  # index 1 = bold

# ── Palette (Telegram dark) ────────────────────────────────────────────────────

BG          = (14, 22, 33)       # dark navy
HEADER_BG   = (23, 33, 43)
USER_BUBBLE = (30, 107, 189)     # blue
BOT_BUBBLE  = (30, 39, 50)       # dark
TEXT_WHITE  = (255, 255, 255)
TEXT_MUTED  = (150, 168, 180)
ACCENT      = (106, 194, 105)    # green checkmark
BRAND       = (41, 182, 246)     # brand blue

W, H = 1080, 1920

# ── Fonts ──────────────────────────────────────────────────────────────────────

def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_REG, size, index=1 if bold else 0)
    except Exception:
        return ImageFont.load_default()


# ── Post parser ────────────────────────────────────────────────────────────────

@dataclass
class Post:
    number: int
    title: str
    category: str   # word / error / slang / quiz / usecase
    raw: str        # full post text (inside ```)
    tts_script: str # clean text for TTS


def _parse_posts(md_path: Path) -> list[Post]:
    text = md_path.read_text(encoding="utf-8")
    posts = []

    # Match: ### Пост N — <title>  then  ``` ... ```
    pattern = re.compile(
        r"### Пост (\d+) — (.+?)\n```\n(.*?)```",
        re.DOTALL,
    )
    for m in pattern.finditer(text):
        num   = int(m.group(1))
        title = m.group(2).strip()
        raw   = m.group(3).strip()

        # Category from emoji
        if "Слово" in title or "Фраза" in title:
            cat = "word"
        elif "Ошибк" in title:
            cat = "error"
        elif "Slang" in title or "slang" in raw[:20]:
            cat = "slang"
        elif "quiz" in title.lower() or "Quiz" in title:
            cat = "quiz"
        else:
            cat = "usecase"

        # TTS: strip markdown bold/italic, keep readable text
        tts = re.sub(r"\*\*(.+?)\*\*", r"\1", raw)
        tts = re.sub(r"__(.+?)__", r"\1", tts)
        tts = re.sub(r"_(.+?)_", r"\1", tts)
        tts = re.sub(r"→|←|✅|❌|💬|📌|🔥|🎤|💀|🌶|📊|🚀", "", tts)
        tts = re.sub(r"Практикуйся в @\w+", "", tts)
        tts = re.sub(r"\n{3,}", "\n\n", tts).strip()
        # Keep first 3 paragraphs for TTS length
        paras = [p.strip() for p in tts.split("\n\n") if p.strip()]
        tts = "  ".join(paras[:3])

        posts.append(Post(num, title, cat, raw, tts))

    return posts


# ── Chat message builder ───────────────────────────────────────────────────────

def _chat_lines(post: Post) -> list[tuple[str, str]]:
    """Returns list of (sender, text): 'user' or 'bot'."""
    if post.category == "word":
        word_match = re.search(r"\*\*(\w[\w\s]+)\*\*", post.raw)
        word = word_match.group(1) if word_match else "this word"
        return [
            ("user", f"What does \"{word}\" mean?"),
            ("bot",  _extract_first_block(post.raw)),
            ("user", "Can you give me an example?"),
            ("bot",  _extract_examples(post.raw)),
        ]
    elif post.category == "error":
        return [
            ("user", "Можешь проверить мой English?"),
            ("bot",  _extract_error_block(post.raw)),
            ("user", "Понял! Спасибо за разбор"),
            ("bot",  "Отлично! Теперь это не забудешь 💪"),
        ]
    elif post.category == "slang":
        word_match = re.search(r'\*\*"?(.+?)"?\*\*', post.raw)
        word = word_match.group(1) if word_match else "slang"
        return [
            ("user", f"What does \"{word}\" mean in English?"),
            ("bot",  _extract_first_block(post.raw)),
        ]
    else:
        return [
            ("user", "Расскажи про этот English?"),
            ("bot",  _extract_first_block(post.raw)),
        ]


def _extract_first_block(raw: str) -> str:
    clean = re.sub(r"\*\*(.+?)\*\*", r"\1", raw)
    clean = re.sub(r"__(.+?)__", r"\1", clean)
    clean = re.sub(r"_(.+?)_", r"\1", clean)
    lines = [l.strip() for l in clean.split("\n") if l.strip()]
    return "\n".join(lines[:4])


def _extract_examples(raw: str) -> str:
    lines = []
    for line in raw.split("\n"):
        if "💬" in line or line.strip().startswith('"') or "__" in line:
            clean = re.sub(r"__(.+?)__", r"\1", line)
            clean = re.sub(r"💬", "", clean).strip()
            if clean:
                lines.append(clean)
    return "\n".join(lines[:2]) or _extract_first_block(raw)


def _extract_error_block(raw: str) -> str:
    lines = []
    for line in raw.split("\n"):
        if "❌" in line or "✅" in line:
            clean = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
            lines.append(clean.strip())
    return "\n".join(lines[:4]) or _extract_first_block(raw)


# ── Frame renderer ─────────────────────────────────────────────────────────────

def _draw_rounded_rect(draw: ImageDraw.ImageDraw, xy, radius: int, fill) -> None:
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=fill)


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, current = [], ""
    for w in words:
        test = (current + " " + w).strip()
        bbox = font.getbbox(test)
        if bbox[2] - bbox[0] > max_w and current:
            lines.append(current)
            current = w
        else:
            current = test
    if current:
        lines.append(current)
    return lines


def _text_height(lines: list[str], font: ImageFont.FreeTypeFont, line_gap: int = 8) -> int:
    if not lines:
        return 0
    bbox = font.getbbox("Ag")
    lh = bbox[3] - bbox[1]
    return len(lines) * lh + (len(lines) - 1) * line_gap


def render_frame(
    messages: list[tuple[str, str, bool]],  # (sender, text, show_typing)
    post: Post,
    progress: float = 1.0,
) -> np.ndarray:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    f_small  = _font(28)
    f_body   = _font(34)
    f_bold   = _font(36, bold=True)
    f_header = _font(40, bold=True)
    f_brand  = _font(32)
    f_time   = _font(26)

    # ── Header ──
    draw.rectangle([0, 0, W, 130], fill=HEADER_BG)
    # Avatar circle
    draw.ellipse([24, 24, 106, 106], fill=BRAND)
    draw.text((65, 50), "E", font=_font(44, bold=True), fill=TEXT_WHITE, anchor="mm")
    # Bot name + status
    draw.text((130, 35), "EngSpeech Bot", font=f_header, fill=TEXT_WHITE)
    draw.text((130, 88), "онлайн", font=f_small, fill=ACCENT)

    # ── Divider ──
    draw.line([0, 130, W, 130], fill=(40, 55, 70), width=1)

    # ── Messages ──
    pad_x = 20
    bubble_max_w = int(W * 0.75)
    y = 160

    for sender, text, typing in messages:
        is_user = sender == "user"
        font = f_body
        bubble_pad_x, bubble_pad_y = 20, 14
        max_text_w = bubble_max_w - bubble_pad_x * 2

        if typing:
            # Typing indicator
            dot_y = y + 18
            for i, dx in enumerate([0, 28, 56]):
                alpha = 0.4 + 0.6 * ((progress * 3 + i) % 1)
                c = int(150 + 105 * alpha)
                draw.ellipse([pad_x + 20 + dx, dot_y, pad_x + 34 + dx, dot_y + 14], fill=(c, c, c))
            y += 56
            continue

        # Wrap text (handle newlines)
        all_lines = []
        for para in text.split("\n"):
            wrapped = _wrap(para, font, max_text_w)
            all_lines.extend(wrapped if wrapped else [""])

        text_h = _text_height(all_lines, font, line_gap=6)
        bub_h = text_h + bubble_pad_y * 2 + 30  # +30 for timestamp
        bub_w = min(bubble_max_w, max(200,
            max(font.getbbox(l)[2] - font.getbbox(l)[0] for l in all_lines if l) + bubble_pad_x * 2
        ))

        if is_user:
            bx1 = W - pad_x - bub_w
            bx2 = W - pad_x
        else:
            bx1 = pad_x
            bx2 = pad_x + bub_w

        by1 = y
        by2 = y + bub_h

        color = USER_BUBBLE if is_user else BOT_BUBBLE
        _draw_rounded_rect(draw, [bx1, by1, bx2, by2], radius=18, fill=color)

        # Text
        ty = by1 + bubble_pad_y
        lh = font.getbbox("Ag")[3] - font.getbbox("Ag")[1]
        for line in all_lines:
            if line:
                draw.text((bx1 + bubble_pad_x, ty), line, font=font, fill=TEXT_WHITE)
            ty += lh + 6

        # Timestamp
        draw.text((bx2 - bubble_pad_x, by2 - 26), "14:14", font=f_time,
                  fill=TEXT_MUTED, anchor="rs")

        y = by2 + 12

        if y > H - 200:
            break

    # ── Bottom branding ──
    draw.rectangle([0, H - 110, W, H], fill=HEADER_BG)
    draw.text((W // 2, H - 68), "@EngSpeechBot", font=f_brand, fill=BRAND, anchor="mm")
    draw.text((W // 2, H - 30), "AI-репетитор английского", font=f_small, fill=TEXT_MUTED, anchor="mm")

    return np.array(img)


# ── TTS ────────────────────────────────────────────────────────────────────────

async def _tts(text: str, out_path: str) -> None:
    import edge_tts
    # Russian TTS for narration
    communicate = edge_tts.Communicate(text, voice="ru-RU-DmitryNeural")
    await communicate.save(out_path)


# ── Video composer ─────────────────────────────────────────────────────────────

async def generate_video(post: Post, out_path: Path) -> None:
    from moviepy.editor import ImageSequenceClip, AudioFileClip, CompositeAudioClip

    chat_lines = _chat_lines(post)
    fps = 30

    # Build frame timeline:
    # Each message appears after a pause, held for reading time
    timeline: list[tuple[float, list]] = []  # (timestamp, messages_so_far)

    t = 1.0
    shown: list[tuple[str, str, bool]] = []

    for i, (sender, text) in enumerate(chat_lines):
        # Typing indicator for bot
        if sender == "bot":
            typing_duration = min(2.5, len(text) * 0.015 + 0.8)
            timeline.append((t, shown + [(sender, text, True)]))
            t += typing_duration
        else:
            t += 0.3

        shown = shown + [(sender, text, False)]
        timeline.append((t, list(shown)))

        # Hold time: longer for longer messages
        hold = max(2.0, len(text) * 0.04)
        t += hold

    total_duration = t + 1.5

    # Generate frames
    frames = []
    frame_times = np.arange(0, total_duration, 1 / fps)

    current_msgs: list = []
    tl_idx = 0

    for ft in frame_times:
        while tl_idx < len(timeline) and timeline[tl_idx][0] <= ft:
            current_msgs = timeline[tl_idx][1]
            tl_idx += 1
        progress = (ft % 1.0)
        frame = render_frame(current_msgs, post, progress)
        frames.append(frame)

    # TTS audio
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
        tts_path = tf.name

    tts_text = post.tts_script[:500]
    try:
        await _tts(tts_text, tts_path)
        has_audio = os.path.exists(tts_path) and os.path.getsize(tts_path) > 0
    except Exception as e:
        print(f"  TTS error: {e}")
        has_audio = False

    # Compose video
    clip = ImageSequenceClip(frames, fps=fps)

    if has_audio:
        try:
            audio = AudioFileClip(tts_path)
            # If TTS longer than video, extend video; if shorter, trim audio
            if audio.duration > clip.duration:
                clip = clip.set_duration(audio.duration)
            audio = audio.subclip(0, min(audio.duration, clip.duration))
            clip = clip.set_audio(audio)
        except Exception as e:
            print(f"  Audio error: {e}")

    clip.write_videofile(
        str(out_path),
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        logger=None,
        ffmpeg_params=["-crf", "23", "-preset", "fast"],
    )

    if has_audio and os.path.exists(tts_path):
        os.unlink(tts_path)

    print(f"  Saved: {out_path.name}")


# ── CLI ────────────────────────────────────────────────────────────────────────

async def main() -> None:
    parser = argparse.ArgumentParser(description="EngSpeech TikTok video generator")
    parser.add_argument("--index", type=int, default=0, help="Post number (1-based). 0 = random.")
    parser.add_argument("--all", action="store_true", help="Generate all posts.")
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
            print(f"Post {args.index} not found. Available: {[p.number for p in posts]}")
            return
        targets = matches
    else:
        import random
        targets = [random.choice(posts)]

    for post in targets:
        slug = re.sub(r"[^\w]", "_", post.title)[:40].strip("_")
        out_path = OUT_DIR / f"post_{post.number:02d}_{slug}.mp4"
        print(f"Generating post {post.number}: {post.title}")
        await generate_video(post, out_path)

    print(f"\nDone. Videos saved to {OUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
