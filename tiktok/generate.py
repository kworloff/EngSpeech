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
import struct
import tempfile
import wave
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

BG          = (14, 22, 33)
HEADER_BG   = (23, 33, 43)
USER_BUBBLE = (30, 107, 189)
BOT_BUBBLE  = (30, 39, 50)
TEXT_WHITE  = (255, 255, 255)
TEXT_MUTED  = (150, 168, 180)
ACCENT      = (106, 194, 105)
BRAND       = (41, 182, 246)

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


def render_frame(messages: list[tuple[str, str, bool]], progress: float) -> np.ndarray:
    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    f_small  = _font(28)
    f_body   = _font(34)
    f_header = _font(40, bold=True)
    f_time   = _font(26)
    f_brand  = _font(32)
    f_sub    = _font(26)

    # ── Header ──
    draw.rectangle([0, 0, W, 130], fill=HEADER_BG)
    draw.ellipse([24, 24, 106, 106], fill=BRAND)
    draw.text((65, 65), "E", font=_font(44, bold=True), fill=TEXT_WHITE, anchor="mm")
    draw.text((130, 35), "EngSpeech Bot", font=f_header, fill=TEXT_WHITE)
    draw.text((130, 88), "онлайн", font=f_small, fill=ACCENT)
    draw.line([0, 130, W, 130], fill=(40, 55, 70), width=1)

    # ── Messages ──
    pad_x      = 20
    bubble_max = int(W * 0.75)
    bpad_x, bpad_y = 22, 14
    y = 158

    for sender, text, typing in messages:
        is_user = sender == "user"

        if typing:
            cx = pad_x + 20
            for i in range(3):
                alpha = abs(math.sin((progress * 3 + i) * math.pi))
                c = int(80 + 120 * alpha)
                draw.ellipse([cx, y + 14, cx + 16, y + 30], fill=(c, c, c))
                cx += 28
            y += 58
            continue

        font = f_body
        max_tw = bubble_max - bpad_x * 2
        all_lines: list[str] = []
        for para in text.split("\n"):
            wrapped = _wrap_text(para, font, max_tw)
            all_lines.extend(wrapped or [""])

        lh = font.getbbox("Ag")[3] - font.getbbox("Ag")[1] + 6
        text_h  = max(1, len(all_lines)) * lh
        bub_h   = text_h + bpad_y * 2 + 28
        text_ws = [font.getbbox(l)[2] for l in all_lines if l]
        bub_w   = min(bubble_max, max(220, (max(text_ws) if text_ws else 200) + bpad_x * 2))

        if is_user:
            bx1, bx2 = W - pad_x - bub_w, W - pad_x
        else:
            bx1, bx2 = pad_x, pad_x + bub_w

        by1, by2 = y, y + bub_h
        _rounded_rect(draw, [bx1, by1, bx2, by2], r=18,
                      fill=USER_BUBBLE if is_user else BOT_BUBBLE)

        ty = by1 + bpad_y
        for line in all_lines:
            if line:
                draw.text((bx1 + bpad_x, ty), line, font=font, fill=TEXT_WHITE)
            ty += lh

        draw.text((bx2 - bpad_x, by2 - 24), "14:14", font=f_time,
                  fill=TEXT_MUTED, anchor="rs")

        y = by2 + 14
        if y > H - 180:
            break

    # ── Bottom branding ──
    draw.rectangle([0, H - 110, W, H], fill=HEADER_BG)
    draw.text((W // 2, H - 68), "@EngSpeechBot", font=f_brand, fill=BRAND, anchor="mm")
    draw.text((W // 2, H - 30), "AI-репетитор английского", font=f_sub, fill=TEXT_MUTED, anchor="mm")

    return np.array(img)


# ── Ambient music generator ────────────────────────────────────────────────────

def _generate_ambient_wav(duration_sec: float, path: str, sample_rate: int = 44100) -> None:
    """Generate a soft lo-fi ambient loop using layered sine waves."""
    n = int(sample_rate * duration_sec)
    t = np.linspace(0, duration_sec, n, endpoint=False)

    # Chord: Am — A3, C4, E4, G4 (relaxed, lo-fi feel)
    freqs = [220.0, 261.63, 329.63, 392.0]
    sig = sum(0.08 * np.sin(2 * np.pi * f * t) for f in freqs)

    # Sub bass — A2
    sig += 0.06 * np.sin(2 * np.pi * 110.0 * t)

    # Slight harmonic shimmer
    sig += 0.03 * np.sin(2 * np.pi * 659.25 * t)

    # Slow LFO tremolo (~0.5 Hz)
    lfo = 0.85 + 0.15 * np.sin(2 * np.pi * 0.5 * t)
    sig *= lfo

    # Fade in / out (2 sec each)
    fade = int(sample_rate * 2)
    sig[:fade] *= np.linspace(0, 1, fade)
    sig[-fade:] *= np.linspace(1, 0, fade)

    # Normalize & convert to int16
    sig = np.clip(sig / np.max(np.abs(sig)) * 0.7, -1, 1)
    pcm = (sig * 32767).astype(np.int16)

    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _get_music_path(duration_sec: float) -> str | None:
    """Returns path to a music file (existing or generated ambient)."""
    music_files = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    if music_files:
        import random
        return str(random.choice(music_files))

    # Generate ambient track
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    _generate_ambient_wav(duration_sec, tmp.name)
    return tmp.name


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
    music_path = _get_music_path(total_duration)
    music_is_tmp = music_path and music_path.startswith(tempfile.gettempdir())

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

    for tmp in [tts_tmp.name]:
        if os.path.exists(tmp):
            os.unlink(tmp)
    if music_is_tmp and music_path and os.path.exists(music_path):
        os.unlink(music_path)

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
