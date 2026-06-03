import asyncio
import re

import httpx


def _extract_youtube_id(url: str) -> str | None:
    patterns = [
        r'(?:v=)([0-9A-Za-z_-]{11})',
        r'youtu\.be/([0-9A-Za-z_-]{11})',
        r'(?:embed/)([0-9A-Za-z_-]{11})',
        r'(?:shorts/)([0-9A-Za-z_-]{11})',
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    return None


def _get_yt_transcript_sync(video_id: str) -> str:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        transcript = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
        return " ".join(s.text for s in transcript.snippets)
    except Exception:
        return ""


async def fetch_youtube_transcript(url: str) -> str:
    vid_id = _extract_youtube_id(url)
    if not vid_id:
        return ""
    text = await asyncio.to_thread(_get_yt_transcript_sync, vid_id)
    return text[:5000]


async def fetch_article_text(url: str) -> str:
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
            resp.raise_for_status()
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(resp.text, "lxml")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:5000]
    except Exception:
        return ""


async def fetch_content(url: str) -> tuple[str, str]:
    """Returns (text, source_type). source_type: 'youtube' | 'article' | ''"""
    url = url.strip()
    if "youtube.com" in url or "youtu.be" in url:
        text = await fetch_youtube_transcript(url)
        return (text, "youtube") if text else ("", "")
    text = await fetch_article_text(url)
    return (text, "article") if text else ("", "")
