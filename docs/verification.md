# Verification

These are the checks run against the local deployment.

## OpenMAIC health

```json
{"success":true,"status":"ok","version":"0.1.0","accessCodeConfigured":true,
 "capabilities":{"webSearch":false,"imageGeneration":true,"videoGeneration":false,"tts":true}}
```

## Model configuration

- Providers: `verboo-sub`, `pollinations`, `edge-tts`, `whisper-asr`, `vlm-ocr`, `builtin`.
- Document slot resolves to `vlm-ocr`.
- TTS provider exposes 131 voices.
- Default voice: `en-US-AvaMultilingualNeural`.
- 62 male / 63 female voices; 50 languages.
- 8 Syriac voices.

## Image generation

`POST /api/generate/image` with `{"prompt":"a red apple","width":1024,"height":1024}`:

- HTTP 200.
- Base64 JPEG returned.
- The app rejects 512×512 because its minimum pixel rule is 655,360; the shim itself accepts 256–2048.

## Text-to-speech

`POST /api/generate/tts` returned 200 with base64 MP3 for:

- `ar-EG-ShakirNeural`
- `he-IL-HilaNeural`
- `syr-x-FemaleNeural` with Syriac input `ܫܠܡܐ`
- `syr-x-MaleNeural`
- `syr-x-Male3Neural` in a generated Syriac classroom

### Diacritics

Different vocalizations produced different audio hashes:

- Arabic: `عَلَم` / `عِلْم` / `عُلْم` / `علم`
- Hebrew: `שָׁלוֹם עוֹלָם` vs `שלום עולם`
- Syriac: `ܫܠܵܡܵܐ` vs `ܫܠܡܐ`

Syriac transliteration now preserves harakat:

```text
ܫܠܵܡܵܐ ܥܠ ܥܠܡܐ  ->  شلَمَا عل علما
```

### Syriac voice metrics

- 12 phrase tests across female/male voices: all valid MP3.
- All 8 Syriac voices synthesized successfully.
- Female median F0: ~205 Hz.
- Male median F0: ~103 Hz.
- Whisper ASR round-trip heard `شلما العالم` for `ܫܠܡܐ ܥܠ ܥܠܡܐ`.

## Document parsing

`POST /api/parse-pdf` with a generated two-page PDF:

- HTTP 200.
- Parser: `mineru` (VLM OCR path).
- Page count: 2.
- Markdown returned.

`POST /api/materials` with raw PDF bytes:

- HTTP 201.
- Polling with the same cookie jar reached `extraction.status == "ready"`.
- Extractor: `mineru`.
- 2 pages, 140 characters.

## Classroom generation

`POST /api/generate-classroom` with:

```json
{"requirement":"a 3-scene mini lesson about photosynthesis","language":"en"}
```

- HTTP 202.
- Polled to `runState == "completed"`.
- 3 scenes generated.
- Classroom URL returned and rendered in headless Chromium.

### Voice assignment

English classroom example:

| Role | Voice |
|---|---|
| Teacher | `en-US-AvaMultilingualNeural` |
| Assistant | `en-US-EmmaMultilingualNeural` |
| Student | `en-US-AndrewMultilingualNeural` |
| Student | `en-US-AnaNeural` |

Arabic classroom example:

| Role | Voice |
|---|---|
| Teacher | `ar-SA-ZariyahNeural` |
| Assistant | `ar-EG-SalmaNeural` |
| Student | `ar-JO-TaimNeural` |
| Student | `ar-AE-FatimaNeural` |

Syriac classroom example:

| Role | Voice |
|---|---|
| Teacher | `syr-x-Male3Neural` |
| Assistant | `syr-x-FemaleNeural` |
| Student | `syr-x-MaleNeural` |
| Student | `syr-x-Female2Neural` |
| Student | `syr-x-Female3Neural` |

### Egyptian Arabic classroom

Requirement: `"a 2-scene mini lesson about the water cycle in Egyptian Arabic, عامية مصرية"`.

- Directive: *"Teach the entire lesson in Egyptian Arabic colloquial (عامية مصرية)... Avoid formal Modern Standard Arabic."*
- Assistant: `ar-EG-SalmaNeural`, Student: `ar-EG-ShakirNeural`.
- Egyptian-voice TTS confirmed by Whisper ASR round-trip: *"المية بتتبخر من البحر وبتطلع في السماء وبعدين بتنزل تاني مطر"*.

**Narrator pinning:** the app persists the last voice you pick as the global narrator and pins it onto the teacher when language and gender match. If your teacher lands on a non-Egyptian voice, switch the global narrator voice once (Settings → voices) to an `ar-EG` voice.

## Egyptian dialect TTS

`POST /api/generate/tts` with `egy-x-FemaleNeural` / `egy-x-MaleNeural`:

- HTTP 200, WAV audio (24 kHz mono PCM).
- Whisper ASR round-trip: *"أهلا بكم يا جماعة النهر ده هنشع دورة المية في الطبيعة"* —
  intelligible Egyptian dialect confirmed.
- Cold start ~67 s (model load); warm clips ~24 s.

## Capabilities

```json
{"maxCount":20,"maxTotalBytes":524288000,"maxDocumentBytes":209715200}
```

## OCR engines

- OCRia-nano via LiteParse: PDF and image OCR, ~1.8 s for a 2-page test PDF.
- Syriac OCR: PP-OCR and calamari models, line-based, RTL output reversed.
- Legacy `.doc` conversion through LibreOffice: verified.
