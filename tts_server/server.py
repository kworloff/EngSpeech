import io
import os

import numpy as np
import soundfile as sf
import torch
from chatterbox.tts import ChatterboxTTS
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI()

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
model = ChatterboxTTS.from_pretrained(device=DEVICE)

VOICE_SAMPLE_PATH = os.environ.get("VOICE_SAMPLE", "")


class TTSRequest(BaseModel):
    text: str
    voice_sample: str = ""  # optional base64 audio, overrides file


def _generate(text: str, audio_prompt_path: str = "") -> bytes:
    if audio_prompt_path and os.path.exists(audio_prompt_path):
        wav = model.generate(text, audio_prompt_path=audio_prompt_path)
    else:
        wav = model.generate(text)

    buf = io.BytesIO()
    sf.write(buf, wav.squeeze().cpu().numpy(), model.sr, format="OGG", subtype="VORBIS")
    buf.seek(0)
    return buf.read()


@app.post("/api/tts")
async def tts(request: TTSRequest):
    if not request.text.strip():
        raise HTTPException(400, "text is empty")
    try:
        ogg_bytes = _generate(request.text, VOICE_SAMPLE_PATH)
        return Response(content=ogg_bytes, media_type="audio/ogg")
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/voice-sample")
async def upload_voice_sample(file: UploadFile = File(...)):
    """Upload a WAV/OGG file to use as voice clone reference."""
    global VOICE_SAMPLE_PATH
    data = await file.read()
    path = "/root/tts-server/voice_sample.wav"
    with open(path, "wb") as f:
        f.write(data)
    VOICE_SAMPLE_PATH = path
    return {"status": "ok", "path": path}


@app.get("/health")
async def health():
    return {"status": "ok", "device": DEVICE}
