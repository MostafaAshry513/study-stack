"""Authentic Arabic TTS service — NAMAA-Egyptian-TTS (Chatterbox multilingual).

Why this engine: the verboo API keys on this box expose chat models only (no
/audio/speech), and among everything reachable the NAMAA Egyptian fine-tune
produced the highest-fidelity Arabic by ASR round-trip. Voice cloning from
**real human** reference recordings is what makes the output sound human
instead of synthetic.

Voices are cloned from real human Arabic recordings (not from another TTS).
"""
import io
import os
import threading
import time

import soundfile as sf
from fastapi import FastAPI
from fastapi.responses import Response

MODEL_DIR = os.environ.get('NAMAA_MODEL_DIR', '/root/models/namaa-egyptian')
REF_DIR = os.environ.get('EGY_REF_DIR', '/root/shims/egyptian-tts/refs/human')

app = FastAPI(title='arabic-tts')
_dicta = {'m': None, 'lock': threading.Lock()}


def get_dicta():
    """Dicta Hebrew diacritizer (ONNX). Restores niqqud so Hebrew TTS reads
    the correct vowels instead of guessing them."""
    with _dicta['lock']:
        if _dicta['m'] is None:
            from dicta_onnx import Dicta
            _dicta['m'] = Dicta(os.environ.get('DICTA_MODEL', '/root/models/dicta/model.onnx'))
        return _dicta['m']
_state = {'model': None, 'lock': threading.Lock(), 'gen_lock': threading.Lock()}

# Voice -> (reference clip, exaggeration, cfg_weight). The two human references
# are different real speakers, so the voices stay distinct.
VOICES = {
    'ar-x-HumanANeural': ('voice_a.wav', 0.40, 0.30),
    'ar-x-HumanBNeural': ('voice_b.wav', 0.35, 0.35),
    # Egyptian-dialect aliases kept for the earlier classroom configs.
    'egy-x-FemaleNeural': ('voice_a.wav', 0.40, 0.30),
    'egy-x-MaleNeural': ('voice_b.wav', 0.35, 0.35),
}


def get_model():
    with _state['lock']:
        if _state['model'] is None:
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            _state['model'] = ChatterboxMultilingualTTS.from_local(
                ckpt_dir=MODEL_DIR, device='cpu'
            )
        return _state['model']


@app.get('/health')
def health():
    return {
        'ok': True,
        'service': 'arabic-tts',
        'engine': 'namaa-egyptian (chatterbox mtl)',
        'voices': list(VOICES.keys()),
        'loaded': _state['model'] is not None,
        'human_references': True,
    }


VOWEL_TO_MATRES = {
    '\u05BB': 'ו', '\u05B9': 'ו', '\u05BA': 'ו',   # kubutz, holam, holam-haser
    '\u05B4': 'י',                                     # hiriq
    '\u05B5': 'י', '\u05B6': 'ה',                     # tsere, segol
}


def _clean_matres(text: str) -> str:
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in '\u05B0\u05B1\u05B2\u05B3\u05B4\u05B5\u05B6\u05B7\u05B8\u05B9\u05BA\u05BB\u05BC\u05C1\u05C2\u05C7':
            out.append(ch)
            i += 1
            continue
        # A letter followed by marks, then a vowel letter spelling the same sound.
        j = i + 1
        marks = []
        while j < n and '\u05B0' <= text[j] <= '\u05C7':
            marks.append(text[j])
            j += 1
        nxt = text[j] if j < n else ''
        if nxt and any(VOWEL_TO_MATRES.get(m) == nxt for m in marks):
            marks = [m for m in marks if VOWEL_TO_MATRES.get(m) != nxt]
        out.append(ch)
        out.extend(marks)
        i = j
    return ''.join(out)


@app.post('/v1/hebrew/diacritize')
def hebrew_diacritize(body: dict):
    text = str(body.get('text') or '')
    if not text.strip():
        return {'text': text, 'diacritized': False}
    try:
        out = get_dicta().add_diacritics(text)
        if isinstance(out, list):
            out = out[0] if out else text
        cleaned = _clean_matres(out)
        cleaned = cleaned.replace('\u05BC\u05BB\u05D5', '\u05D5\u05BC').replace('\u05BB\u05D5', '\u05D5\u05BC')
        return {'text': cleaned, 'diacritized': True}
    except Exception as e:
        print('dicta failed:', e, flush=True)
        return {'text': text, 'diacritized': False}


@app.get('/v1/voices')
def voices():
    return {
        'voices': [
            {'id': vid, 'name': f'Arabic — human clone {vid.split("-")[2]}', 'gender': 'neutral', 'language': 'ar'}
            for vid in VOICES
        ]
    }


@app.post('/v1/audio/speech')
def speech(body: dict):
    text = str(body.get('input') or '').strip()
    voice = str(body.get('voice') or 'ar-x-HumanANeural')
    speed = float(body.get('speed') or 1.0)
    language = str(body.get('language') or 'ar')
    if not text:
        return Response('{"error":"empty input"}', status_code=400, media_type='application/json')

    ref_name, exaggeration, cfg_weight = VOICES.get(voice, VOICES['ar-x-HumanANeural'])
    ref = os.path.join(REF_DIR, ref_name)
    model = get_model()
    t0 = time.time()
    # Serialize generation: the model is stateful and CPU-bound.
    with _state['gen_lock']:
        try:
            import torch, random
            import numpy as np
            seed = abs(hash((text[:40], voice))) % (2**31)
            torch.manual_seed(seed)
            random.seed(seed)
            np.random.seed(seed)
        except Exception:
            pass
        wav = model.generate(
            text,
            language_id=language,
            audio_prompt_path=ref,
            exaggeration=exaggeration,
            cfg_weight=cfg_weight,
            temperature=0.5,
        )
    audio = wav.squeeze(0).numpy()
    sr = model.sr
    if speed and abs(speed - 1.0) > 0.02:
        try:
            import numpy as np
            idx = np.arange(0, len(audio), speed)
            audio = np.interp(idx, np.arange(len(audio)), audio).astype(audio.dtype)
        except Exception:
            pass
    print(f'ar-tts: voice={voice} {len(text)} chars {time.time()-t0:.1f}s', flush=True)
    buf = io.BytesIO()
    sf.write(buf, audio, sr, format='WAV')
    return Response(content=buf.getvalue(), media_type='audio/wav')
