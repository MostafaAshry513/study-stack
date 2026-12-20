"""Syriac line OCR using nomikos-project/syriac-htr-ppocr_rec ONNX model."""
import json
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

MODEL_PATH = os.environ.get("SYRIAC_OCR_MODEL", "/root/syriac-ocr/model.onnx")
_sess = None
_charset = None


def _load():
    global _sess, _charset
    if _sess is None:
        _sess = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
        meta = _sess.get_modelmeta().custom_metadata_map
        _charset = json.loads(meta["charset"])
    return _sess, _charset


def _decode(logits, charset):
    idx = logits.argmax(axis=2)[0]
    out = []
    prev = -1
    for i in idx:
        if i != prev and i != 0:
            out.append(charset[int(i)])
        prev = int(i)
    return "".join(out)


def _recognize_line(img: Image.Image) -> str:
    sess, charset = _load()
    gray = img.convert("L")
    bbox = gray.point(lambda p: 0 if p > 200 else 255).getbbox()
    if not bbox:
        return ""
    crop = img.crop(bbox).convert("RGB")
    w, h = crop.size
    if h <= 0:
        return ""
    new_w = max(8, int(round(w * 96 / h)))
    arr = np.array(crop.resize((new_w, 96), Image.BICUBIC)).astype(np.float32) / 255.0
    arr = 1.0 - arr  # model expects inverted input
    arr = arr.transpose(2, 0, 1)[None]
    logits = sess.run(None, {"image": arr})[0]
    text = _decode(logits, charset)
    # The model emits RTL lines in visual order; reverse to logical order.
    return text[::-1]


def _split_lines(img: Image.Image):
    gray = np.array(img.convert("L"))
    ink = (gray < 200).any(axis=1)
    lines = []
    start = None
    for y, has_ink in enumerate(ink):
        if has_ink and start is None:
            start = y
        elif not has_ink and start is not None:
            if y - start >= 4:
                lines.append((start, y))
            start = None
    if start is not None:
        lines.append((start, len(ink)))
    return lines


def ocr_syriac_image(image_path_or_bytes) -> str:
    """OCR a Syriac document image (or bytes) line by line."""
    if isinstance(image_path_or_bytes, (bytes, bytearray)):
        import io
        img = Image.open(io.BytesIO(image_path_or_bytes))
    else:
        img = Image.open(image_path_or_bytes)
    img = img.convert("RGB")
    lines = _split_lines(img)
    if not lines:
        return _recognize_line(img)
    out = []
    for y0, y1 in lines:
        crop = img.crop((0, max(0, y0 - 2), img.width, min(img.height, y1 + 2)))
        text = _recognize_line(crop)
        if text.strip():
            out.append(text.strip())
    return "\n".join(out)


# ---- Second Syriac engine: calamari (West Syriac HTR) ----
_cal_sess = None
_cal_charset = None


def _load_calamari():
    global _cal_sess, _cal_charset
    if _cal_sess is None:
        path = os.environ.get("SYRIAC_CALAMARI_MODEL", "/root/syriac-ocr/calamari.onnx")
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        _cal_sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
        _cal_charset = json.loads(_cal_sess.get_modelmeta().custom_metadata_map["charset"])
    return _cal_sess, _cal_charset


def _recognize_line_calamari(img: Image.Image) -> str:
    sess, charset = _load_calamari()
    gray = img.convert("L")
    bbox = gray.point(lambda p: 0 if p > 200 else 255).getbbox()
    if not bbox:
        return ""
    crop = gray.crop(bbox)
    w, h = crop.size
    if h <= 0:
        return ""
    new_w = max(8, int(round(w * 48 / h)))
    arr = np.array(crop.resize((new_w, 48), Image.BICUBIC)).astype(np.float32)
    # calamari expects (1, time, 48, 1) i.e. arr.T[None,:,:,None]
    a = arr.T[None, :, :, None]
    outs = sess.run(None, {"image": a, "image_lengths": np.array([arr.shape[1]], dtype=np.int64)})
    logits = outs[0][0]
    idx = logits.argmax(axis=1)
    out = []
    prev = -1
    for i in idx:
        if i != prev and i != 0:
            out.append(charset[int(i)])
        prev = int(i)
    return "".join(out)


def ocr_syriac_calamari(image_path_or_bytes) -> str:
    if isinstance(image_path_or_bytes, (bytes, bytearray)):
        import io
        img = Image.open(io.BytesIO(image_path_or_bytes))
    else:
        img = Image.open(image_path_or_bytes)
    img = img.convert("RGB")
    lines = _split_lines(img)
    if not lines:
        return _recognize_line_calamari(img)
    out = []
    for y0, y1 in lines:
        crop = img.crop((0, max(0, y0 - 2), img.width, min(img.height, y1 + 2)))
        text = _recognize_line_calamari(crop)
        if text.strip():
            out.append(text.strip())
    return "\n".join(out)


def _syriac_score(text: str) -> float:
    """Heuristic confidence: fraction of Syriac chars and length."""
    if not text:
        return 0.0
    syr = sum(1 for c in text if 0x0700 <= ord(c) <= 0x074F)
    return syr / max(1, len(text))


def ocr_syriac_best(image_path_or_bytes) -> tuple[str, str]:
    """Run both Syriac engines and return (text, engine) picking the more Syriac-looking result."""
    candidates = []
    for name, fn in (("ppocr", ocr_syriac_image), ("calamari", ocr_syriac_calamari)):
        try:
            text = fn(image_path_or_bytes)
            if text.strip():
                candidates.append((name, text))
        except Exception as e:
            print(f"syriac engine {name} failed: {e}", flush=True)
    if not candidates:
        return "", ""
    # Prefer the result with more Syriac characters; tie-break by length.
    best = max(candidates, key=lambda kv: (_syriac_score(kv[1]), len(kv[1])))
    return best[1], best[0]
