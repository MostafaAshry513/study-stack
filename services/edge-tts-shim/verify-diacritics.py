#!/usr/bin/env python3
"""Verify Arabic harakat, Hebrew niqqud, and Syriac vowel points reach TTS."""
import hashlib
import json
import urllib.parse
import urllib.request

TTS = "http://127.0.0.1:8801/v1/audio/speech"
TRANSLIT = "http://127.0.0.1:8801/v1/syriac/transliterate?text="


def synth(text, voice):
    req = urllib.request.Request(
        TTS,
        data=json.dumps({
            "model": "edge-neural", "input": text, "voice": voice,
            "speed": 1.0, "response_format": "mp3",
        }).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.status, r.read()


def digest(audio):
    return hashlib.md5(audio).hexdigest()


def main():
    results = {"ok": True, "tests": []}

    arabic = [
        ("fatha", "عَلَم", "ar-SY-AmanyNeural"),
        ("kasra", "عِلْم", "ar-SY-AmanyNeural"),
        ("damma", "عُلْم", "ar-SY-AmanyNeural"),
        ("plain", "علم", "ar-SY-AmanyNeural"),
    ]
    arabic_hashes = {}
    for label, text, voice in arabic:
        status, audio = synth(text, voice)
        arabic_hashes[label] = digest(audio)
        results["tests"].append({"lang": "ar", "label": label, "text": text, "status": status,
                                 "bytes": len(audio), "md5": arabic_hashes[label]})
        if status != 200 or not audio:
            results["ok"] = False
    results["arabic_variants_distinct"] = len(set(arabic_hashes.values())) == len(arabic_hashes)
    if not results["arabic_variants_distinct"]:
        results["ok"] = False

    hebrew = [
        ("niqqud", "שָׁלוֹם עוֹלָם", "he-IL-HilaNeural"),
        ("plain", "שלום עולם", "he-IL-HilaNeural"),
    ]
    hebrew_hashes = {}
    for label, text, voice in hebrew:
        status, audio = synth(text, voice)
        hebrew_hashes[label] = digest(audio)
        results["tests"].append({"lang": "he", "label": label, "text": text, "status": status,
                                 "bytes": len(audio), "md5": hebrew_hashes[label]})
        if status != 200 or not audio:
            results["ok"] = False
    results["hebrew_niqqud_changes_audio"] = hebrew_hashes.get("niqqud") != hebrew_hashes.get("plain")
    if not results["hebrew_niqqud_changes_audio"]:
        results["ok"] = False

    syriac = [
        ("vocalized", "ܫܠܵܡܵܐ", "syr-x-FemaleNeural"),
        ("plain", "ܫܠܡܐ", "syr-x-FemaleNeural"),
    ]
    syriac_hashes = {}
    for label, text, voice in syriac:
        status, audio = synth(text, voice)
        syriac_hashes[label] = digest(audio)
        results["tests"].append({"lang": "syr", "label": label, "text": text, "status": status,
                                 "bytes": len(audio), "md5": syriac_hashes[label]})
        if status != 200 or not audio:
            results["ok"] = False
    results["syriac_vowel_points_change_audio"] = syriac_hashes.get("vocalized") != syriac_hashes.get("plain")
    if not results["syriac_vowel_points_change_audio"]:
        results["ok"] = False

    with urllib.request.urlopen(TRANSLIT + urllib.parse.quote("ܫܠܵܡܵܐ"), timeout=30) as r:
        translit = json.loads(r.read().decode())
    results["syriac_transliteration"] = translit.get("transliterated")
    results["syriac_harakat_present"] = any(0x064B <= ord(c) <= 0x0652 for c in translit.get("transliterated", ""))
    if not results["syriac_harakat_present"]:
        results["ok"] = False

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
