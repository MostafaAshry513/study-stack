# StudyStack

**A local-first AI classroom for multilingual university study materials.**

I built this to turn dense lecture PDFs, scans, and notes — especially Arabic, Hebrew, and Syriac materials — into interactive, narrated lessons that run on my own machine.

![English classroom](screenshots/classroom-english.png)

<p align="center">
  <img src="screenshots/classroom-arabic.png" width="49%" alt="Arabic classroom" />
  <img src="screenshots/classroom-syriac.png" width="49%" alt="Syriac classroom" />
</p>

> **University context:** Built while studying Hebrew at the **Faculty of Languages and Translation, Al-Azhar University** (enrolled August 2025, expected graduation 2029).  
> See [docs/university-context.md](docs/university-context.md) for the full write-up.

---

## The problem

University study material is messy:

- Lecture notes arrive as scanned PDFs, images, DOCX, PPTX, XLSX, and legacy Office files.
- Multilingual material is poorly served by general tools. Arabic and Hebrew vowel markings are often ignored, and Syriac is rarely supported at all.
- Cloud “AI classroom” tools are expensive, rate-limited, and require uploading personal study material.
- Even when a tool supports multiple agents, every agent often gets the same voice.

I wanted a local stack that could:

1. Read my study materials.
2. Generate a structured, interactive lesson.
3. Narrate it with distinct, language-appropriate voices.
4. Run on my own machine, with a public endpoint and self-healing services.

## What it does

- **Document parsing** — PDF, images, DOCX, PPTX, XLSX, HTML, CSV/TSV, TXT/MD, and legacy `.doc/.ppt/.xls` via LibreOffice.
- **OCR** — OCRia-nano (LiteParse) as the primary engine, VLM OCR fallback, and a dedicated Syriac OCR path with two HTR models.
- **Text-to-speech** — 131 neural voices across 50 languages, including 8 Syriac transliterated voices, Arabic/Hebrew/Syriac vowel-marking support, and **Egyptian colloquial Arabic (العامية المصرية)** dialect casting.
- **Speech recognition** — local Whisper (`faster-whisper`, small, CPU int8).
- **Image generation** — Pollinations/Flux through an OpenAI-compatible shim.
- **Automatic voice casting** — each generated teacher/assistant/student gets a distinct voice chosen by language, gender, age, tone, and role.
- **Public access** — access-code gate, firewall rule, and a self-healing systemd watchdog.
- **Operations** — PostgreSQL, nightly backups, log rotation, health checks, and memory guard.

## Architecture

```mermaid
flowchart LR
  U[Student browser] -->|HTTP :3100| A[OpenMAIC 1.7]
  A -->|chat / outline / agents| V[Verboo bridge :8787]
  A -->|image generation| I[Image shim :8790]
  A -->|TTS| T[Edge TTS shim :8801]
  A -->|ASR| W[Whisper ASR shim :8803]
  A -->|PDF / documents| O[VLM OCR parser :8886]
  O -->|primary| L[LiteParse + OCRia-nano]
  O -->|fallback| R[Verboo router VLM]
  O -->|Syriac| S[Syriac OCR: PP-OCR + calamari]
  A --> DB[(PostgreSQL :5432)]
```

## What I built

### 1. OpenMAIC integration and patches

- Installed and configured OpenMAIC 1.7.
- Added English as the default locale and moved English/Arabic to the top of the locale list.
- Added HTML/CSV document formats and raised upload, bundle, extraction, text-budget, deadline, and body-size limits.
- Renamed the self-hosted parser display to **Document Parser (VLM OCR)**.
- Added **best-fit voice assignment** at classroom creation:
  - Language, gender, age, tone, and role scoring.
  - Distinct voice per agent.
  - Teacher voice matches course language and gender.
- Added prompt rules requiring **harakat** for Arabic, **niqqud** for Hebrew, and **Syriac vowel points** in generated lessons.

### 2. Local shim services

| Service | Port | Purpose |
|---|---:|---|
| Image shim | 8790 | OpenAI Images API → Pollinations/Flux, with retry/backoff |
| Edge TTS shim | 8801 | OpenAI Speech API → Edge neural voices, 131 voices, prosody, retries, fallback |
| Whisper ASR shim | 8803 | OpenAI Transcriptions API → faster-whisper |
| VLM OCR parser | 8886 | MinerU-compatible `/file_parse` → OCRia-nano, VLM fallback, Syriac OCR |

### 3. Syriac OCR

- Primary Syriac engine: `nomikos-project/syriac-htr-ppocr_rec`.
- Second engine: `nomikos-project/syriac-htr-calamari`.
- Line segmentation, ONNX inference, CTC decoding, RTL output reversal.
- Script routing so Arabic/Hebrew/Latin pages do not get misclassified as Syriac.
- Legacy Office conversion through LibreOffice.

### 4. Syriac TTS

No native Syriac neural voice exists in the available engines, so I built a transliteration-based pipeline:

- Syriac script → Arabic consonants + harakat.
- 8 pseudo-voices mapped to Syrian, Egyptian, Saudi, and Lebanese Arabic neural voices.
- Verified with ASR round-trip, duration, RMS, and F0 checks.
- Female median F0 ≈ 205 Hz; male median F0 ≈ 103 Hz.

### 5. Operations

- PostgreSQL 16 local database.
- systemd oneshot + persistent watchdog that restarts unhealthy services.
- Health checks for every shim.
- Nightly `pg_dump` + materials/config backup with 14-day retention.
- Hourly log rotation.
- Access-code gate for the public endpoint.

## Tech stack

**Languages:** TypeScript, JavaScript, Python, Bash  
**Frameworks:** Next.js 16, React, FastAPI, Uvicorn  
**Data:** PostgreSQL 16, SQLite/JSON persistence, local filesystem  
**AI/ML:** OpenAI-compatible APIs, ONNX Runtime, LiteParse, OCRia-nano, faster-whisper, Edge neural TTS  
**Infra:** Linux, systemd, cron, nginx-less direct public port, firewall, `prlimit`  
**Tools:** pnpm, Playwright, LibreOffice headless, Hugging Face Hub

## Verification

See [docs/verification.md](docs/verification.md) for the full checklist. Highlights:

- `/api/health` → 200, `imageGeneration: true`, `tts: true`.
- `/api/model-config` → all custom providers and 131 TTS voices.
- Image generation → 200, base64 JPEG.
- TTS → 200 for Arabic, Hebrew, and Syriac voices.
- PDF parse → 200, parser `mineru` (VLM OCR path), markdown output.
- Material upload → 201, extraction reaches `ready`.
- Classroom generation → completed, 3 scenes, distinct agent voices.
- Arabic/Hebrew/Syriac vowel markings produce different TTS audio.
- Syriac OCR and Syriac TTS tested with real files.

## University context

- **University:** Al-Azhar University
- **Faculty:** Faculty of Languages and Translation
- **Field of study:** Hebrew
- **Enrolled:** August 2025
- **Expected graduation:** 2029
- **Location:** Qaha, Qalyubia, Egypt

See [docs/university-context.md](docs/university-context.md) for the full write-up.

## Repository layout

```text
study-stack/
├── README.md
├── LICENSE
├── services/
│   ├── image-shim/
│   ├── edge-tts-shim/
│   ├── whisper-asr/
│   └── vlm-ocr/
├── deploy/
│   ├── openmaic.example.yml
│   ├── .env.example
│   ├── start-stack.sh
│   ├── backup.sh
│   ├── rotate-logs.sh
│   └── *.service
├── docs/
│   ├── architecture.md
│   ├── features.md
│   ├── setup.md
│   ├── verification.md
│   ├── university-context.md
│   ├── skills.md
│   └── troubleshooting.md
├── screenshots/
└── patches/
```

## Setup

See [docs/setup.md](docs/setup.md). Short version:

```bash
# 1. Clone OpenMAIC and install dependencies
# 2. Install PostgreSQL and create the `openmaic` database
# 3. Copy deploy/.env.example to .env.local and fill in keys
# 4. Copy deploy/openmaic.example.yml to openmaic.yml
# 5. Install Python/Node dependencies for the shims
# 6. Run deploy/start-stack.sh
```

## License

Code in this repository is MIT-licensed. See [LICENSE](LICENSE).

**Model weights are not included.** OCRia-nano and the Syriac HTR models have their own licenses; see [docs/licensing.md](docs/licensing.md) before redistributing or using them commercially.
