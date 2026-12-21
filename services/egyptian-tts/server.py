"""Authentic Egyptian Arabic TTS service (NAMAA-Egyptian-TTS / Chatterbox).

OpenAI-compatible surface:
  POST /v1/audio/speech  {input, voice, speed} -> audio/wav bytes
Voices: egy-x-FemaleNeural, egy-x-MaleNeural (speaker refs cloned from Edge
Egyptian voices; generation itself is the NAMAA Egyptian-dialect model, so the
prosody and rhythm are genuinely Egyptian, not MSA).
Model loads lazily on first request and stays warm.
"""
import io
import os
import threading
import time

import soundfile as sf
from fastapi import FastAPI
from fastapi.responses import Response

MODEL_DIR = os.environ.get('NAMAA_MODEL_DIR', '/root/models/namaa-egyptian')
REF_DIR = os.environ.get('EGY_REF_DIR', '/root/shims/egyptian-tts/refs')
PORT = int(os.environ.get('PORT', '8805'))

app = FastAPI(title='egyptian-tts')
_state = {'model': None, 'lock': threading.Lock()}

VOICE_REFS = {
    'egy-x-FemaleNeural': os.path.join(REF_DIR, 'female_src.mp3'),
    'egy-x-MaleNeural': os.path.join(REF_DIR, 'male_src.mp3'),
}


def get_model():
    with _state['lock']:
        if _state['model'] is None:
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            _state['model'] = ChatterboxMultilingualTTS.from_local(
                ckpt_dir=MODEL_DIR, device='cpu'
            )
        return _state['model']


def _wav_response(audio, sr):
    buf = io.BytesIO()
    sf.write(buf, audio, sr, format='WAV')
    data = buf.getvalue()
    return Response(content=data, media_type='audio/wav')


@app.get('/health')
def health():
    return {
        'ok': True,
        'service': 'egyptian-tts',
        'engine': 'namaa-egyptian (chatterbox)',
        'voices': list(VOICE_REFS.keys()),
        'loaded': _state['model'] is not None,
    }


@app.post('/v1/audio/speech')
def speech(body: dict):
    text = str(body.get('input') or '').strip()
    voice = str(body.get('voice') or 'egy-x-FemaleNeural')
    speed = float(body.get('speed') or 1.0)
    if not text:
        return Response(
            content='{"error":"empty input"}', status_code=400,
            media_type='application/json',
        )
    ref = VOICE_REFS.get(voice, VOICE_REFS['egy-x-FemaleNeural'])
    model = get_model()
    t0 = time.time()
    wav = model.generate(
        text,
        language_id='ar',
        audio_prompt_path=ref,
        exaggeration=0.2,
        cfg_weight=0.4,
        temperature=0.65,
    )
    audio = wav.squeeze(0).numpy()
    sr = model.sr
    # Simple speed adjust by resampling length via linear interpolation
    if speed and abs(speed - 1.0) > 0.02:
        try:
            import numpy as np
            idx = np.arange(0, len(audio), speed)
            audio = np.interp(idx, np.arange(len(audio)), audio).astype(audio.dtype)
        except Exception:
            pass
    print(f'egy-tts: voice={voice} {len(text)} chars in {time.time()-t0:.1f}s', flush=True)
    return _wav_response(audio, sr)
