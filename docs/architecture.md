# Architecture

## Overview

StudyStack is a local-first stack that wraps OpenMAIC with four small OpenAI-compatible services. OpenMAIC handles the classroom UI, generation pipeline, persistence, and provider configuration. The shims adapt local/free backends to the provider contracts OpenMAIC already understands.

```mermaid
flowchart TB
  subgraph Browser
    U[Student]
  end

  subgraph App["OpenMAIC :3100"]
    API[Next.js API routes]
    GEN[Generation runner]
    DB[(PostgreSQL :5432)]
  end

  subgraph Models["Chat / reasoning"]
    V[Verboo bridge :8787]
    R[Verboo router]
  end

  subgraph Shims["Local shims"]
    IMG[Image shim :8790]
    TTS[Edge TTS shim :8801]
    EG[Egyptian TTS shim :8805]
    ASR[Whisper ASR :8803]
    OCR[VLM OCR parser :8886]
  end

  subgraph OCRStack["OCR internals"]
    LP[LiteParse + OCRia-nano]
    SYR[Syriac HTR: PP-OCR + calamari]
    LO[LibreOffice headless]
    VLM[VLM OCR fallback]
  end

  U -->|HTTP| API
  API --> GEN
  GEN --> DB
  GEN -->|chat / outline / agents| V
  GEN -->|image| IMG
  GEN -->|TTS| TTS
  GEN -->|ASR| ASR
  GEN -->|PDF / documents| OCR
  OCR --> LP
  OCR --> SYR
  OCR --> LO
  OCR --> VLM
  VLM --> R
```

## Ports

| Port | Service | Bound to |
|---:|---|---|
| 3100 | OpenMAIC | `0.0.0.0` (public, access-code gated) |
| 5432 | PostgreSQL | `127.0.0.1` |
| 8787 | Verboo bridge (external to this repo) | `127.0.0.1` |
| 8790 | Image shim | `127.0.0.1` |
| 8801 | Edge TTS shim | `127.0.0.1` |
| 8803 | Whisper ASR shim | `127.0.0.1` |
| 8886 | VLM OCR parser | `127.0.0.1` |
| 8805 | Egyptian TTS shim | `127.0.0.1` |

## Request flows

### Chat / outline / agents

OpenMAIC calls the verboo bridge with an OpenAI-compatible chat request. The bridge exposes subscription models such as `pro/glm-5.3-flash`, `pro/deepseek-v4-pro`, and `pro/deepseek-v4.1-flash`.

### Image generation

OpenMAIC's `openai-image` adapter calls:

- `GET /v1/models/:id` for the connectivity probe.
- `POST /v1/images/generations` with `{model, prompt, n, size}`.

The shim requests Pollinations/Flux, clamps dimensions to 256–2048, and returns `{data:[{b64_json}]}`. It retries 429/5xx responses with backoff.

### TTS

OpenMAIC's `openai-tts` adapter calls `POST /v1/audio/speech` with `{model, input, voice, speed, response_format:"mp3"}` and expects raw `audio/mpeg` bytes.

The shim:

- Loads 131 voices from `voices.json`.
- Maps Syriac pseudo-voices through a Syriac → Arabic transliteration.
- Applies subtle per-voice pitch/rate prosody.
- Retries Edge websocket failures and falls back to a same-language/same-gender voice.

### ASR

OpenMAIC sends multipart audio to `POST /v1/audio/transcriptions`. The shim writes a temporary file with the original extension, runs `faster-whisper` (`small`, CPU, int8), and returns `{text, language, segments}`.

### Document parsing

OpenMAIC speaks the MinerU 2.x contract:

- `POST /file_parse` with multipart `files[]`, `parse_method`, `backend`, `return_content_list`, `return_images`.
- Response: `{results: {"<fileName>": {md_content, images, content_list}}}`.

The shim routes by file type:

- **PDF/images** → OCRia-nano via LiteParse, with VLM fallback.
- **Syriac pages** → PP-OCR + calamari line models, with script detection.
- **DOCX** → mammoth → HTML → text.
- **PPTX** → python-pptx text per slide.
- **XLSX** → openpyxl → Markdown tables.
- **HTML** → tag stripping.
- **CSV/TSV** → Markdown tables.
- **TXT/MD** → passthrough.
- **Legacy `.doc/.ppt/.xls`** → LibreOffice headless conversion first.

## Persistence

- PostgreSQL stores OpenMAIC's runtime data, course library, and material metadata.
- Uploaded material bytes live under `OpenMAIC-main/data/materials`.
- Backups dump PostgreSQL and tar the materials/config directories.

## Self-healing

`deploy/start-stack.sh` checks each port, starts missing services, verifies `/health` on each shim (and `/api/health` on OpenMAIC), and restarts services whose port is open but health fails. A persistent systemd watchdog runs it every 30 seconds. A memory guard restarts the Whisper or VLM OCR shims if RSS exceeds ~2.5 GB.
