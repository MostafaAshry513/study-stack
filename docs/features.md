# Features

## Document parsing

- PDF (text and scanned pages), JPEG/PNG/WebP/GIF/BMP/TIFF images.
- DOCX, PPTX, XLSX, HTML, CSV, TSV, TXT, Markdown.
- Legacy `.doc`, `.ppt`, `.xls` through LibreOffice headless.
- MinerU-compatible `/file_parse` response with `md_content`, `images`, and `content_list`.
- Per-page `content_list` entries with `page_idx`, `bbox`, `text`, `script`, and `confidence`.
- Adaptive OCR concurrency gate with retry/backoff and `Retry-After` handling.
- OCRia-nano primary engine; VLM fallback when OCRia fails or returns empty.
- Syriac OCR with two independent engines and script routing.
- PDFium pages rendered sequentially (PDFium is not thread-safe).

## Text-to-speech

- 131 Edge neural voices across 50 languages.
- English variants: US, UK, AU, CA, IN, IE, NZ, ZA, SG, HK.
- 30 Arabic voices across dialects.
- Hebrew female/male voices.
- 8 Syriac transliterated voices mapped to Syrian, Egyptian, Saudi, and Lebanese Arabic voices.
- Arabic harakat, Hebrew niqqud, and Syriac vowel points preserved/honored.
- **Egyptian Arabic dialect support**: asking for Egyptian Arabic ("مصري", "عامية", "Egyptian") detects locale `ar-EG`, prefers Egyptian voices (Salma/Shakir) over Gulf/Saudi ones, and makes the outline prompt require Egyptian colloquial Arabic (العامية المصرية) for narration instead of Modern Standard Arabic.
- Subtle per-voice pitch/rate prosody for less mechanical delivery.
- Speed mapping from OpenAI `speed` (0.5–2.0) to Edge rate percentage.
- 3 retries per synthesis plus same-language/same-gender fallback voice.
- Concurrency cap to reduce Edge websocket drops.

## Arabic TTS with human voice cloning

- **NAMAA-Egyptian-TTS** (MIT, Chatterbox multilingual fine-tune) for Arabic.
- Voices cloned from **real human recordings** (`ar-x-HumanANeural`,
  `ar-x-HumanBNeural`) — cloning from a synthetic reference reproduces that
  synthetic timbre, which is why it now sounds human.
- Deterministic: seeded per `(text, voice)`, so the same line renders
  byte-identically every run.
- OpenAI-compatible surface on port 8805; Edge ar-EG fallback on failure.

## Hebrew vowel restoration

- **Dicta** (`dictabert-large-char-menaked`, ONNX) restores niqqud before
  synthesis, so the Hebrew voice reads real vowels instead of inferring them.
- Patched decoder for the joint-head ONNX export plus matres-lectionis cleanup.

## Syriac

- Syriac script is transliterated to Arabic and synthesized with the
  human-clone Arabic engine (no Syriac TTS model exists).

## Speech recognition

- Local `faster-whisper` `small` model, CPU int8.
- Lazy model loading.
- Multipart upload with original file extension preserved.
- VAD filtering and optional language hint.

## Image generation

- OpenAI Images API compatible.
- Pollinations/Flux backend.
- `n` and `size` accepted; dimensions clamped to 256–2048.
- Connectivity probe `GET /v1/models/:id`.
- Retry/backoff on 429/5xx.

## OpenMAIC integration

- All chat, outline, agent, and classroom slots routed through the local verboo bridge.
- Metered router used for OCR VLM fallback.
- Custom providers for images, TTS, ASR, and document parsing.
- English default locale; Arabic second.
- HTML/CSV document formats.
- Raised upload, bundle, extraction, text-budget, deadline, and body-size limits.
- Best-fit voice assignment at classroom creation.
- Teacher voice matches course language and gender.
- Prompt rules for Arabic harakat, Hebrew niqqud, and Syriac vowel points.

## Operations

- PostgreSQL 16 local database.
- Access-code gate for public access.
- systemd oneshot + watchdog.
- Health checks and memory guard.
- Nightly backups with 14-day retention.
- Hourly log rotation.
- Firewall rule for port 3100.
