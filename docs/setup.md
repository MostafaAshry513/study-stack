# Setup

## Prerequisites

- Linux (tested on Ubuntu 24.04)
- Node.js 26+ and pnpm 10+
- Python 3.12+
- PostgreSQL 16
- `curl`, `unzip`, `libreoffice`, `prlimit`, `systemd`
- ~10 GB free disk for dependencies, models, and build output

## 1. Install OpenMAIC

```bash
curl -L -o OpenMAIC-main.zip \
  https://github.com/THU-MAIC/OpenMAIC/archive/refs/heads/main.zip
unzip OpenMAIC-main.zip
cd OpenMAIC-main
pnpm install
```

## 2. PostgreSQL

```bash
sudo apt-get install -y postgresql-16 postgresql-client-16
sudo pg_ctlcluster 16 main start
sudo -u postgres createdb openmaic
```

Allow local trust auth for `127.0.0.1` in `pg_hba.conf` if the connection string has no password.

## 3. Configure OpenMAIC

```bash
cp deploy/.env.example .env.local
cp deploy/openmaic.example.yml openmaic.yml
# edit .env.local: set VERBOO_SUB_KEY, VERBOO_API_KEY, ACCESS_CODE
```

The example config expects a local verboo bridge at `http://127.0.0.1:8787/v1`. Replace the provider URLs if your bridge is elsewhere.

## 4. Install shim dependencies

```bash
# Node TTS shim
cd services/edge-tts-shim
npm install

# Python shims
cd ../..
python3 -m pip install -r services/requirements.txt
```

## 4b. Egyptian TTS model

```bash
mkdir -p models/namaa-egyptian
# download the NAMAA-Egyptian-TTS files (t3_mtl23ls_v2.safetensors,
# s3gen.safetensors, ve.pt, conds.pt, mtl_tokenizer.json, tokenizer.json)
# from https://huggingface.co/NAMAA-Space/NAMAA-Egyptian-TTS
export NAMAA_MODEL_DIR="$PWD/models/namaa-egyptian"
```

The service loads the model lazily on its first request (~67 s cold start).

## 5. Pull OCR models

```bash
# OCRia-nano (about 106 MB)
lit models pull ocria-nano

# Syriac OCR models (download manually; weights are not in this repo)
mkdir -p models
curl -L -o models/syriac-ppocr.onnx \
  https://huggingface.co/nomikos-project/syriac-htr-ppocr_rec/resolve/main/model.onnx
curl -L -o models/syriac-calamari.onnx \
  https://huggingface.co/nomikos-project/syriac-htr-calamari/resolve/main/best.onnx
export SYRIAC_OCR_MODEL="$PWD/models/syriac-ppocr.onnx"
export SYRIAC_CALAMARI_MODEL="$PWD/models/syriac-calamari.onnx"
```

## 6. Build and run

```bash
cd OpenMAIC-main
pnpm build
cd ..
bash deploy/start-stack.sh
```

Open `http://127.0.0.1:3100`.

## 7. systemd

```bash
sudo cp deploy/openmaic-stack.service deploy/openmaic-watchdog.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now openmaic-stack.service openmaic-watchdog.service
```

The units use `%h/study-stack/deploy/start-stack.sh`; adjust the path if your repo lives elsewhere.

## 8. Backups and log rotation

```bash
crontab -e
# 15 3 * * * /path/to/study-stack/deploy/backup.sh
# 0 * * * * /path/to/study-stack/deploy/rotate-logs.sh
```

## 9. Verify

```bash
curl http://127.0.0.1:3100/api/health
curl http://127.0.0.1:8801/health
curl http://127.0.0.1:8886/health
```

See [verification.md](verification.md) for the full checklist.
