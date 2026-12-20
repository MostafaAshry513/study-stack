import os
import tempfile
from typing import Optional

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse
from faster_whisper import WhisperModel

app = FastAPI(title="whisper-asr-shim")
_model: Optional[WhisperModel] = None


def get_model() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel("small", device="cpu", compute_type="int8")
    return _model


@app.get("/health")
def health():
    return {"ok": True, "service": "whisper-asr", "model": "small", "loaded": _model is not None}


@app.post("/v1/audio/transcriptions")
async def transcriptions(
    file: UploadFile = File(...),
    model: str = Form("small"),
    language: Optional[str] = Form(None),
    response_format: Optional[str] = Form(None),
):
    suffix = os.path.splitext(file.filename or "audio.wav")[1] or ".wav"
    data = await file.read()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(data)
        tmp.close()
        kwargs = {"vad_filter": True}
        if language:
            kwargs["language"] = language
        segments, info = get_model().transcribe(tmp.name, **kwargs)
        seg_list = []
        texts = []
        for seg in segments:
            texts.append(seg.text)
            seg_list.append({
                "id": seg.id,
                "start": seg.start,
                "end": seg.end,
                "text": seg.text,
            })
        text = "".join(texts).strip()
        return {
            "text": text,
            "language": getattr(info, "language", language or "en"),
            "segments": seg_list,
        }
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
