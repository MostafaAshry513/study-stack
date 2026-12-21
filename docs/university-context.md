# University context

## At a glance

- **Name:** Mostafa Ashry
- **GitHub:** [MostafaAshry513](https://github.com/MostafaAshry513)
- **University:** Al-Azhar University
- **Faculty:** Faculty of Languages and Translation
- **Field of study:** Hebrew
- **Enrolled:** August 2025
- **Expected graduation:** 2029
- **Location:** Qaha, Qalyubia, Egypt
- **Background:** Self-taught Python developer; freelance Python work since June 2022

## The study problem

I study Hebrew in the Faculty of Languages and Translation at Al-Azhar University. Language study means working with a lot of material that does not fit neatly into one format:

- Lecture notes and textbook pages arrive as PDFs, scans, photos, DOCX, PPTX, and older Office files.
- Arabic, Hebrew, and Syriac materials need accurate OCR that preserves right-to-left text, vowel markings, and non-Latin scripts.
- General AI study tools often ignore Arabic harakat, Hebrew niqqud, and Syriac vowel points, and almost never support Syriac at all.
- Cloud tools can be expensive, rate-limited, or require uploading personal study material.
- Even when a tool supports multiple classroom agents, every agent often gets the same voice.

I wanted a local-first system that could turn my own study materials into structured, narrated lessons and run on a machine I control.

## What I built

- A local OpenMAIC deployment with custom OCR, TTS, ASR, and image-generation services.
- Document parsing for PDF, images, DOCX, PPTX, XLSX, HTML, CSV/TSV, TXT/MD, and legacy Office formats.
- OCRia-nano via LiteParse as the primary OCR engine, with a VLM fallback.
- A dedicated Syriac OCR pipeline using two HTR models.
- A Syriac TTS pipeline that transliterates Syriac script to Arabic and synthesizes with Arabic neural voices.
- 131 neural voices across 50 languages, with automatic best-fit voice casting for teachers and students.
- Prompt rules requiring Arabic harakat, Hebrew niqqud, and Syriac vowel points in generated lessons.
- Egyptian colloquial Arabic (العامية المصرية) support: dialect detection, ar-EG voice casting, and prompts that write narration in spoken Egyptian instead of formal فصحى.
- A public, access-code-protected endpoint with a self-healing systemd watchdog, backups, and log rotation.

## Why it matters for my studies

- I can upload my own lecture material and get a structured classroom instead of reading raw PDFs.
- Hebrew and Arabic material is handled with the vowel markings that language study depends on.
- Syriac material — which general tools usually ignore — has both OCR and TTS paths.
- The system runs locally, so I can use it without paying per-request cloud costs or uploading personal material.
- Building it forced me to work across TypeScript, Python, PostgreSQL, Linux services, OCR, TTS, ASR, and model licensing.

## What I learned

- Full-stack integration across Next.js, FastAPI, Node.js, and PostgreSQL.
- Designing and debugging OCR and TTS pipelines for low-resource scripts.
- Working with ONNX Runtime, CTC decoding, RTL text, and neural voice catalogs.
- Debugging flaky third-party APIs and websocket streams.
- Linux service management, health checks, backups, and log rotation.
- Reading model licenses and handling model weights responsibly.

## Evidence

- [Screenshots](../screenshots/)
- [Verification results](verification.md)
- [Architecture](architecture.md)
- [Skills](skills.md)
- [GitHub profile](https://github.com/MostafaAshry513)
