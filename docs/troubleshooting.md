# Troubleshooting notes

## Edge TTS websocket drops

Symptom: `Stream closed before the synthesis completed (no turn.end received)`.

Mitigations in `services/edge-tts-shim/server.mjs`:

- 3 retry attempts per synthesis.
- Concurrency cap of 4 websocket sessions.
- Same-language/same-gender fallback voice.
- 120 s synthesis timeout.

## Pollinations 503

Symptom: `pollinations 503: The Classic API is at its limit right now`.

Mitigation: the image shim retries 429/5xx responses with backoff (3 attempts).

## faster-whisper on PyAV 19

Symptom: `TypeError: open() got an unexpected keyword argument 'metadata_errors'`.

`faster-whisper` 1.2.1 calls `av.open(..., metadata_errors="ignore")`, which PyAV 19 removed. The local fix was:

```python
# faster_whisper/audio.py
with av.open(input_file, mode="r") as container:
```

A cleaner long-term fix is to pin a compatible `av` version or upgrade `faster-whisper`.

## Egyptian TTS slow first clip

The NAMAA model loads on the service's first request (~67 s cold start) and
stays warm (~4 GB RSS). Warm clips take ~24 s on CPU. If the first classroom
narration clips time out, wait for the model load, then regenerate.

## PDFium thread safety

PDFium is not thread-safe. The OCR shim renders pages sequentially and opens a fresh `PdfDocument` per page. OCR workers run after rendering.

## OCRia-nano returns empty content

The VLM fallback uses the verboo router with:

```json
{"reasoning_effort":"none","temperature":1.0}
```

With reasoning enabled, the model can spend its whole turn thinking and return empty content. `reasoning_effort: none` produced reliable ~6 s calls.

## Access-code cookie on plain HTTP

OpenMAIC sets `Secure` cookies in production builds. For plain HTTP deployments, set:

```bash
COOKIE_SECURE=0
```

Otherwise browsers do not store the access cookie and every request is treated as a new owner.

## Port 3000 conflict

Port 3000 was occupied by an unrelated bot server. The stack uses port 3100 instead.

## Next.js standalone warning

`next start` prints a warning about `output: standalone`, but serves correctly. The alternative is `node .next/standalone/server.js`.
