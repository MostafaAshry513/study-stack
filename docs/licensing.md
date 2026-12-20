# Licensing and model weights

## This repository

The code in this repository is MIT-licensed. See the root `LICENSE`.

## OpenMAIC

OpenMAIC is MIT-licensed, copyright THU-MAIC. Keep its license and attribution when redistributing the fork.

## OCRia-nano

OCRia-nano weights are published under an **AI Pubs Open RAIL-M-based license** with restrictions, including commercial-use thresholds and restrictions on competing document-parsing products. The weights are not included in this repository.

Users should review the model license before use:

- https://huggingface.co/llamaindex/OCRia-nano

## Syriac HTR models

The `nomikos-project/syriac-htr-ppocr_rec` and `nomikos-project/syriac-htr-calamari` model repositories did not include an explicit license file when checked. The weights are not included in this repository. Link to the upstream repositories and contact the authors for licensing terms before redistributing or using them commercially.

## Other dependencies

- LiteParse: Apache-2.0
- msedge-tts: MIT
- faster-whisper: MIT
- Whisper model weights: MIT (OpenAI)
- FastAPI, Uvicorn, httpx: MIT/BSD-style licenses

## Edge TTS endpoint

`msedge-tts` calls Microsoft Edge's Read Aloud endpoint. This is an unofficial integration; review Microsoft's terms before relying on it in production or redistributing it.

## Secrets and user data

Do not commit:

- `.env.local`
- `openmaic.yml` with real keys
- access codes
- API keys
- uploaded materials
- backups
- model weights
- logs
