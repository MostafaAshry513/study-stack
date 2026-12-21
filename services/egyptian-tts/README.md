# Egyptian TTS service

Authentic Egyptian Arabic dialect TTS (port 8805), OpenAI-compatible:

    POST /v1/audio/speech  {input, voice, speed} -> audio/wav

Voices:
- `egy-x-FemaleNeural`
- `egy-x-MaleNeural`

## Engine

**NAMAA-Egyptian-TTS** (`NAMAA-Space/NAMAA-Egyptian-TTS`, MIT) — a Chatterbox
multilingual fine-tune trained for natural Egyptian dialect speech. The speaker
voice comes from reference clips cloned from the Edge Egyptian voices, so the
two variants stay distinct female/male while the prosody and rhythm remain
genuinely Egyptian — not Modern Standard Arabic.

## Performance (CPU only)

- Cold start (model load + first clip): ~67 s
- Warm clip: ~24 s
- The model stays warm in memory (~4 GB RSS); the stack's memory guard
  deliberately skips this service.
