# Arabic TTS — human voice cloning

Port **8805**. OpenAI-compatible: `POST /v1/audio/speech {input, voice, speed}` → WAV.

## Why this engine

The verboo API keys on this deployment expose **chat models only** — there is no
`/audio/speech` route and no TTS model in either the subscription bridge or the
metered router. So the best available TTS is the strongest local neural model.

`NAMAA-Egyptian-TTS` (MIT) is a Chatterbox-multilingual fine-tune for Egyptian
dialect. What makes the output sound human is that the **voice prompts are real
human recordings**, not synthesized ones — cloning from a synthetic reference
reproduces that synthetic timbre.

## Voices

| Voice | Reference |
|---|---|
| `ar-x-HumanANeural` | real human Arabic speaker A |
| `ar-x-HumanBNeural` | real human Arabic speaker B |
| `egy-x-FemaleNeural` / `egy-x-MaleNeural` | aliases kept for older classrooms |

Reference clips are not committed. Put two 5–10 s mono WAVs of real speech at
`refs/human/voice_a.wav` and `voice_b.wav`.

## Determinism

Each request seeds torch/random from `(text, voice)`, so the same line renders
byte-identically every time — classroom narration does not drift between runs.

## Hebrew

`POST /v1/hebrew/diacritize {text}` restores niqqud with **Dicta**
(`dictabert-large-char-menaked`, ONNX). The shim calls it before Hebrew
synthesis so Edge reads real vowels instead of guessing them.

The ONNX export uses a single joint head (`class = nikud * 2 + shin`); the
vendored `dicta_onnx` decoder is patched for that layout plus matres-lectionis
cleanup (`כֻ`+`ו` → `כ`+`וּ`).

## Performance (CPU)

| | |
|---|---|
| Cold start (model load) | ~65 s |
| Warm clip | ~25–40 s |
| Model RSS | ~4 GB (excluded from the memory guard) |
