# Services

| Directory | Port | What it does |
|---|---:|---|
| `image-shim/` | 8790 | OpenAI Images API → Pollinations/Flux |
| `edge-tts-shim/` | 8801 | OpenAI Speech API → Edge neural voices, 131 voices, Syriac transliteration |
| `whisper-asr/` | 8803 | OpenAI Transcriptions API → faster-whisper |
| `vlm-ocr/` | 8886 | MinerU-compatible `/file_parse` → OCRia-nano, VLM fallback, Syriac OCR |
| `arabic-tts/` | 8805 | Arabic TTS with human voice cloning (NAMAA/Chatterbox) + Dicta Hebrew niqqud |

## Run manually

```bash
# Image shim
cd image-shim && node server.mjs

# Arabic TTS shim
python3 -m uvicorn server:app --app-dir arabic-tts --host 127.0.0.1 --port 8805

# TTS shim
cd edge-tts-shim && npm install && node server.mjs

# ASR shim
python3 -m uvicorn server:app --app-dir whisper-asr --host 127.0.0.1 --port 8803

# OCR shim
python3 -m uvicorn server:app --app-dir vlm-ocr --host 127.0.0.1 --port 8886
```

## Health checks

```bash
curl http://127.0.0.1:8790/health
curl http://127.0.0.1:8801/health
curl http://127.0.0.1:8803/health
curl http://127.0.0.1:8886/health
```

## Notes

- Model weights are not included.
- Set `SYRIAC_OCR_MODEL` and `SYRIAC_CALAMARI_MODEL` to the downloaded ONNX paths.
- Set `VERBOO_API_KEY` for the VLM OCR fallback.
- The TTS shim expects `voices.json` next to `server.mjs`.
