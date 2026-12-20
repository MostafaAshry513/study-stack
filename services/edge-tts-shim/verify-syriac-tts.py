#!/usr/bin/env python3
"""End-to-end verification for the Syriac TTS pseudo-voices."""
import json
import statistics
import subprocess
import sys
import urllib.request
import urllib.parse
from pathlib import Path

import av
import numpy as np

TTS = "http://127.0.0.1:8801/v1/audio/speech"
ASR = "http://127.0.0.1:8803/v1/audio/transcriptions"
PHRASES = [
    "ܫܠܡܐ ܥܠ ܥܠܡܐ",
    "ܫܠܵܡܵܐ ܥܠ ܥܠܡܐ",
    "ܐܠܗܐ ܡܪܝܐ",
    "ܩܕܝܫܐ ܕܫܡܝܐ",
    "ܐܒܘܢ ܕܒܫܡܝܐ",
    "ܝܫܘܥ ܡܫܝܚܐ",
]


def post_json(url, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.status, r.read()


def decode_mp3(path):
    container = av.open(str(path))
    frames = []
    for frame in container.decode(audio=0):
        arr = frame.to_ndarray()
        if arr.ndim > 1:
            arr = arr.mean(axis=0)
        frames.append(arr.astype(np.float32))
    container.close()
    return np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32)


def rms(samples):
    return float(np.sqrt(np.mean(samples ** 2))) if len(samples) else 0.0


def estimate_f0(samples, sr=24000, fmin=60, fmax=420):
    frame_len = 2048
    hop = 1024
    lags_min = int(sr / fmax)
    lags_max = int(sr / fmin)
    pitches = []
    for start in range(0, len(samples) - frame_len, hop):
        frame = samples[start:start + frame_len]
        frame = frame - frame.mean()
        energy = float(np.mean(frame ** 2))
        if energy < 1e-5:
            continue
        corr = np.correlate(frame, frame, mode="full")[frame_len - 1:]
        if corr[0] <= 0:
            continue
        seg = corr[lags_min:lags_max]
        peak = int(np.argmax(seg))
        if seg[peak] / corr[0] < 0.3:
            continue
        pitches.append(sr / (lags_min + peak))
    return statistics.median(pitches) if pitches else 0.0


def transcribe(path):
    boundary = "----verifyboundary"
    data = Path(path).read_bytes()
    body = []
    body.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n".encode())
    body.append(data)
    body.append(f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\nsmall\r\n".encode())
    body.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"language\"\r\n\r\nar\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        ASR,
        data=b"".join(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode())["text"]


def main():
    output = Path("/tmp/syr_tts_verify")
    output.mkdir(exist_ok=True)
    results = {"phrases": [], "ok": True}
    for voice in ("syr-x-FemaleNeural", "syr-x-MaleNeural"):
        for i, phrase in enumerate(PHRASES):
            status, audio = post_json(TTS, {
                "model": "edge-neural", "input": phrase, "voice": voice,
                "speed": 1.0, "response_format": "mp3",
            })
            path = output / f"{voice}-{i}.mp3"
            path.write_bytes(audio)
            assert status == 200 and audio[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xfa", b"ID"), (voice, phrase, status)
            samples = decode_mp3(path)
            duration = len(samples) / 24000
            level = rms(samples)
            text = transcribe(path)
            f0 = estimate_f0(samples)
            entry = {
                "voice": voice, "phrase": phrase, "status": status, "bytes": len(audio),
                "duration_s": round(duration, 2), "rms": round(level, 4),
                "f0_hz": round(f0, 1), "asr_ar": text,
            }
            results["phrases"].append(entry)
            print(json.dumps(entry, ensure_ascii=False))
            if duration < 0.4 or level < 0.005:
                results["ok"] = False

    female_f0 = [p["f0_hz"] for p in results["phrases"] if p["voice"] == "syr-x-FemaleNeural" and p["f0_hz"]]
    male_f0 = [p["f0_hz"] for p in results["phrases"] if p["voice"] == "syr-x-MaleNeural" and p["f0_hz"]]
    results["female_median_f0"] = round(statistics.median(female_f0), 1) if female_f0 else 0
    results["male_median_f0"] = round(statistics.median(male_f0), 1) if male_f0 else 0
    results["gender_distinct"] = bool(female_f0 and male_f0 and results["female_median_f0"] > results["male_median_f0"])
    if not results["gender_distinct"]:
        results["ok"] = False

    translit_url = "http://127.0.0.1:8801/v1/syriac/transliterate?text=" + urllib.parse.quote("ܫܠܵܡܵܐ ܥܠ ܥܠܡܐ")
    with urllib.request.urlopen(translit_url, timeout=30) as r:
        results["transliteration"] = json.loads(r.read().decode())
    transliterated = results["transliteration"].get("transliterated", "")
    results["transliteration_has_harakat"] = any(0x064B <= ord(c) <= 0x0652 for c in transliterated)
    results["transliteration_uses_vowel_letters"] = any(c in transliterated for c in "اوي")
    if not results["transliteration_has_harakat"]:
        results["ok"] = False

    # All eight Syriac pseudo-voices must synthesize.
    all_voices = list(results["transliteration"].get("voices", {}).keys())
    results["all_voices"] = []
    for voice in all_voices:
        status, audio = post_json(TTS, {
            "model": "edge-neural", "input": "ܫܠܡܐ", "voice": voice,
            "speed": 1.0, "response_format": "mp3",
        })
        ok = status == 200 and audio[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xfa", b"ID")
        results["all_voices"].append({"voice": voice, "status": status, "bytes": len(audio), "ok": ok})
        if not ok:
            results["ok"] = False
    print(json.dumps({k: v for k, v in results.items() if k != "phrases"}, ensure_ascii=False, indent=2))
    Path("/tmp/syr_tts_verify/results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print("VERIFY_OK" if results["ok"] else "VERIFY_FAILED")
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
