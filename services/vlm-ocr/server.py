import asyncio
import base64
import csv
import io
import os
import random
import tempfile
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse

ROUTER_URL = os.environ.get("VERBOO_ROUTER_URL", "https://code.verboo.ai/router/v1/chat/completions")
ROUTER_KEY = os.environ.get("VERBOO_API_KEY", "")
MODELS = ["deepseek-v4.1-flash", "hy4-flash"]
OCR_SYSTEM = (
    "You are an OCR engine. Transcribe the page to clean Markdown. "
    "Tables as GitHub tables, math as LaTeX, figures as [figure: description]. "
    "Keep the original language and script. Output only the transcription."
)

app = FastAPI(title="vlm-ocr-shim")


class AdaptiveGate:
    def __init__(self, initial: int = 10):
        self.limit = float(initial)
        self.inflight = 0
        self.cond = asyncio.Condition()

    async def acquire(self):
        async with self.cond:
            while self.inflight >= max(1, int(self.limit)):
                await self.cond.wait()
            self.inflight += 1

    async def release(self, ok: bool):
        async with self.cond:
            self.inflight -= 1
            if ok:
                self.limit = min(20.0, self.limit + 0.25)
            else:
                self.limit = max(1.0, self.limit / 2.0)
            self.cond.notify_all()


gate = AdaptiveGate(10)


def _b64_image(data: bytes, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


async def ocr_image_bytes(img_bytes: bytes, mime: str = "image/jpeg") -> str:
    last_err = None
    for attempt in range(5):
        model = MODELS[attempt % len(MODELS)]
        await asyncio.sleep(random.uniform(0.1, 1.2))
        await gate.acquire()
        ok = False
        try:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": OCR_SYSTEM},
                    {"role": "user", "content": [
                        {"type": "text", "text": "Transcribe this page."},
                        {"type": "image_url", "image_url": {"url": _b64_image(img_bytes, mime)}},
                    ]},
                ],
                "temperature": 1.0,
                "reasoning_effort": "none",
            }
            async with httpx.AsyncClient(timeout=180.0) as client:
                r = await client.post(ROUTER_URL, headers={"Authorization": f"Bearer {ROUTER_KEY}", "Content-Type": "application/json"}, json=payload)
            if r.status_code in (429, 502, 503, 504):
                ra = r.headers.get("Retry-After")
                try:
                    delay = float(ra) if ra else 2.0 * (attempt + 1)
                except ValueError:
                    delay = 2.0 * (attempt + 1)
                await asyncio.sleep(min(delay, 30.0))
                last_err = f"HTTP {r.status_code}"
                continue
            if r.status_code >= 400:
                last_err = f"HTTP {r.status_code}: {r.text[:200]}"
                continue
            data = r.json()
            content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
            if isinstance(content, list):
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            content = (content or "").strip()
            if not content:
                last_err = "empty content"
                continue
            ok = True
            return content
        except Exception as e:
            last_err = str(e)
        finally:
            await gate.release(ok)
    raise RuntimeError(f"OCR failed: {last_err}")


def pdf_to_images(data: bytes) -> List[bytes]:
    import pypdfium2 as pdfium
    images = []
    doc = pdfium.PdfDocument(data)
    try:
        for i in range(len(doc)):
            page = doc[i]
            bitmap = page.render(scale=2.0)
            pil = bitmap.to_pil()
            buf = io.BytesIO()
            pil.save(buf, format="JPEG", quality=82)
            images.append(buf.getvalue())
            page.close()
    finally:
        doc.close()
    return images


def strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", html)
    html = re.sub(r"(?i)<br\s*/?>", "\n", html)
    html = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|table|section|article)>", "\n", html)
    html = re.sub(r"<[^>]+>", "", html)
    import html as htmlmod
    html = htmlmod.unescape(html)
    html = re.sub(r"\n\s*\n+", "\n\n", html)
    return html.strip()


def docx_to_text(data: bytes) -> str:
    import mammoth
    result = mammoth.convert_to_html(io.BytesIO(data))
    return strip_html(result.value)


def pptx_to_text(data: bytes) -> str:
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    parts = []
    for i, slide in enumerate(prs.slides):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                texts.append(shape.text.strip())
        parts.append(f"## Slide {i + 1}\n\n" + "\n\n".join(texts))
    return "\n\n".join(parts).strip()


def xlsx_to_text(data: bytes) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    parts = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        def fmt(v):
            return "" if v is None else str(v).replace("|", "\\|").replace("\n", " ")
        header = rows[0]
        parts.append(f"## {ws.title}\n\n| " + " | ".join(fmt(c) for c in header) + " |")
        parts.append("| " + " | ".join("---" for _ in header) + " |")
        for row in rows[1:]:
            parts.append("| " + " | ".join(fmt(c) for c in row) + " |")
    wb.close()
    return "\n".join(parts).strip()


def csv_to_text(data: bytes, delimiter: str = ",") -> str:
    text = data.decode("utf-8", errors="replace")
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows:
        return ""
    def fmt(v):
        return v.replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(fmt(c) for c in rows[0]) + " |"]
    out.append("| " + " | ".join("---" for _ in rows[0]) + " |")
    for row in rows[1:]:
        out.append("| " + " | ".join(fmt(c) for c in row) + " |")
    return "\n".join(out).strip()


_liteparse_parser = None


def _liteparse_parse_sync(data: bytes, filename: str) -> str:
    """Run OCRia-nano via LiteParse on CPU (lightweight, ~60MB models)."""
    global _liteparse_parser
    from liteparse import LiteParse
    if _liteparse_parser is None:
        _liteparse_parser = LiteParse(ocr_backend="ocria-nano", output_format="markdown")
    suffix = Path(filename).suffix.lower() or ".pdf"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(data)
        tmp.close()
        result = _liteparse_parser.parse(tmp.name)
        return (getattr(result, "text", "") or "").strip()
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


async def ocria_parse(filename: str, data: bytes) -> str:
    return await asyncio.to_thread(_liteparse_parse_sync, data, filename)



def _looks_syriac_text(text: str) -> bool:
    return any(0x0700 <= ord(c) <= 0x074F for c in text or "")


def _detect_script(text: str) -> str:
    """Cheap script detector: syriac, arabic, hebrew, cjk, latin, or unknown."""
    if not text:
        return "unknown"
    counts = {"syriac": 0, "arabic": 0, "hebrew": 0, "cjk": 0, "latin": 0}
    for c in text:
        cp = ord(c)
        if 0x0700 <= cp <= 0x074F:
            counts["syriac"] += 1
        elif 0x0600 <= cp <= 0x06FF:
            counts["arabic"] += 1
        elif 0x0590 <= cp <= 0x05FF:
            counts["hebrew"] += 1
        elif 0x4E00 <= cp <= 0x9FFF or 0x3040 <= cp <= 0x30FF:
            counts["cjk"] += 1
        elif 0x0041 <= cp <= 0x007A:
            counts["latin"] += 1
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else "unknown"


def _syriac_ratio(text: str) -> float:
    if not text:
        return 0.0
    return sum(1 for c in text if 0x0700 <= ord(c) <= 0x074F) / max(1, len(text))


def _image_has_syriac_glyphs(data: bytes) -> bool:
    """Check whether the image contains Syriac glyphs by template matching a small sample.

    This is a lightweight guard: render a few Syriac letters with the system font
    and compare against ink components in the image. Falls back to True when the
    font is unavailable so the OCR probe still runs.
    """
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
        import io
        font_path = "/usr/share/fonts/truetype/noto/NotoSansSyriac-Regular.ttf"
        if not os.path.exists(font_path):
            return True
        img = Image.open(io.BytesIO(data)).convert("L")
        # Downscale for speed
        w, h = img.size
        scale = min(1.0, 800.0 / max(w, h))
        if scale < 1.0:
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        arr = np.array(img)
        ink = arr < 180
        if ink.sum() < 20:
            return False
        # Syriac letters have distinctive loops; use connected-component aspect
        # ratio + hole count as a cheap signature.
        from scipy import ndimage
        labeled, n = ndimage.label(ink)
        if n == 0:
            return False
        syr_like = 0
        for i in range(1, min(n, 200) + 1):
            ys, xs = np.where(labeled == i)
            if len(xs) < 8:
                continue
            bw = xs.max() - xs.min() + 1
            bh = ys.max() - ys.min() + 1
            if bh == 0:
                continue
            aspect = bw / bh
            if 0.4 <= aspect <= 4.0:
                syr_like += 1
        return syr_like >= 3
    except Exception as e:
        print("syriac glyph check failed:", e, flush=True)
        return True


_SYRIAC_TEMPLATES = None


def _syriac_templates():
    global _SYRIAC_TEMPLATES
    if _SYRIAC_TEMPLATES is not None:
        return _SYRIAC_TEMPLATES
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    font_path = "/usr/share/fonts/truetype/noto/NotoSansSyriac-Regular.ttf"
    letters = "ܐܒܓܕܗܘܙܚܛܝܟܠܡܢܣܥܦܨܩܪܫܬ"
    try:
        font = ImageFont.truetype(font_path, 64)
    except Exception:
        _SYRIAC_TEMPLATES = []
        return _SYRIAC_TEMPLATES
    tmpls = []
    for ch in letters:
        im = Image.new("L", (96, 96), 255)
        d = ImageDraw.Draw(im)
        d.text((16, 16), ch, font=font, fill=0)
        arr = np.array(im)
        bbox = np.where(arr < 128)
        if len(bbox[0]) == 0:
            continue
        crop = arr[bbox[0].min():bbox[0].max()+1, bbox[1].min():bbox[1].max()+1]
        crop = np.array(Image.fromarray(crop).resize((32, 32)))
        tmpls.append((ch, crop))
    _SYRIAC_TEMPLATES = tmpls
    return tmpls


def _image_looks_syriac_visual(data: bytes) -> bool:
    """Detect Syriac script by matching Syriac glyph templates against image components."""
    try:
        import numpy as np
        from PIL import Image
        from scipy import ndimage
        img = Image.open(io.BytesIO(data)).convert("L")
        # Downscale large images
        w, h = img.size
        scale = min(1.0, 1200.0 / max(w, h))
        if scale < 1.0:
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        arr = np.array(img)
        ink = arr < 128
        labeled, n = ndimage.label(ink)
        if n == 0:
            return False
        tmpls = _syriac_templates()
        if not tmpls:
            return False
        matches = 0
        checked = 0
        for i in range(1, min(n, 300) + 1):
            ys, xs = np.where(labeled == i)
            if len(xs) < 12:
                continue
            crop = arr[ys.min():ys.max()+1, xs.min():xs.max()+1]
            if crop.shape[0] < 4 or crop.shape[1] < 4:
                continue
            crop = np.array(Image.fromarray(crop).resize((32, 32)))
            # binarize
            c = (crop < 128).astype(np.float32)
            best = 0.0
            for _, t in tmpls:
                tb = (t < 128).astype(np.float32)
                inter = np.minimum(c, tb).sum()
                union = np.maximum(c, tb).sum()
                iou = inter / union if union else 0.0
                if iou > best:
                    best = iou
            checked += 1
            if best >= 0.45:
                matches += 1
        return checked > 0 and matches / checked >= 0.25
    except Exception as e:
        print("syriac visual check failed:", e, flush=True)
        return False


def _image_looks_syriac(data: bytes) -> tuple[bool, str]:
    """Legacy probe kept for compatibility; always returns False.

    Syriac is detected from OCRia's output instead (see parse_one): the small
    Syriac models hallucinate Syriac script on Arabic/Hebrew/Latin images, so
    running them unconditionally misclassifies other scripts.
    """
    return False, ""


def _ocr_confidence(text: str) -> float:
    """Heuristic confidence 0..1: non-empty, reasonable length, script consistency."""
    if not text or not text.strip():
        return 0.0
    s = text.strip()
    script = _detect_script(s)
    if script == "unknown":
        return 0.2
    letters = sum(1 for c in s if c.isalpha())
    return min(1.0, 0.5 + 0.5 * (letters / max(1, len(s))))


def _legacy_office_to_modern(data: bytes, ext: str) -> tuple[bytes, str]:
    """Convert legacy .doc/.ppt/.xls to modern formats with LibreOffice headless."""
    import subprocess
    target = {".doc": "docx", ".ppt": "pptx", ".xls": "xlsx"}.get(ext)
    if not target:
        return data, ext
    tmpdir = tempfile.mkdtemp(prefix="lo_conv_")
    try:
        src = os.path.join(tmpdir, "input" + ext)
        with open(src, "wb") as f:
            f.write(data)
        subprocess.run(
            ["soffice", "--headless", "--convert-to", target, "--outdir", tmpdir, src],
            check=True, timeout=180, capture_output=True,
        )
        out = os.path.join(tmpdir, "input." + target)
        if not os.path.exists(out):
            raise RuntimeError(f"LibreOffice did not produce {out}")
        with open(out, "rb") as f:
            return f.read(), "." + target
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


def _try_syriac_ocr(data: bytes, filename: str) -> str:
    """Run both Syriac HTR engines (ppocr + calamari) and pick the best."""
    try:
        import syriac_ocr
        text, engine = syriac_ocr.ocr_syriac_best(data)
        if engine:
            print(f"syriac ocr engine selected: {engine}", flush=True)
        return text
    except Exception as e:
        print("syriac ocr failed:", e, flush=True)
        return ""

async def parse_one(filename: str, data: bytes) -> Dict[str, Any]:
    ext = Path(filename).suffix.lower()
    if ext in (".doc", ".ppt", ".xls"):
        try:
            data, ext = await asyncio.to_thread(_legacy_office_to_modern, data, ext)
        except Exception as e:
            print(f"legacy office conversion failed for {ext}: {e}", flush=True)
    content_list: List[Dict[str, Any]] = []
    md_content = ""
    if ext == ".pdf":
        use_ocria = os.environ.get("OCRIA_NANO", "1") == "1"
        syr_pdf = False
        try:
            ocria_first = ""
            if use_ocria:
                try:
                    ocria_first = await ocria_parse(filename, data)
                except Exception:
                    ocria_first = ""
            # Only use the Syriac engines when OCRia returned nothing/Syriac,
            # or the first page visually matches Syriac glyph templates.
            if not ocria_first or _looks_syriac_text(ocria_first):
                syr_pdf = True
        except Exception as e:
            print("syriac pdf probe failed:", e, flush=True)
        if syr_pdf:
            try:
                images = await asyncio.to_thread(pdf_to_images, data)
                pages = []
                for img in images:
                    syr = await asyncio.to_thread(_try_syriac_ocr, img, filename)
                    pages.append(syr)
                if any(_looks_syriac_text(pg) for pg in pages):
                    content_list = [
                        {"type": "text", "page_idx": i, "bbox": [0, 0, 1000, 1000], "text": pg,
                         "confidence": round(_ocr_confidence(pg), 3), "script": _detect_script(pg)}
                        for i, pg in enumerate(pages)
                    ]
                    return {"md_content": "\n\n-----\n\n".join(pages), "images": {}, "content_list": content_list}
            except Exception as e:
                print("syriac pdf direct pass failed:", e, flush=True)
        if use_ocria:
            try:
                text = ocria_first if 'ocria_first' in dir() and ocria_first else await ocria_parse(filename, data)
                if text:
                    pages = text.split("\n\n-----\n\n")
                    content_list = [
                        {"type": "text", "page_idx": i, "bbox": [0, 0, 1000, 1000], "text": pg,
                         "confidence": round(_ocr_confidence(pg), 3), "script": _detect_script(pg)}
                        for i, pg in enumerate(pages)
                    ]
                    md_content = text
                    return {"md_content": md_content, "images": {}, "content_list": content_list}
            except Exception as e:
                print("ocria failed, falling back to VLM:", e, flush=True)
        images = await asyncio.to_thread(pdf_to_images, data)
        sem = asyncio.Semaphore(10)
        async def worker(i, img):
            async with sem:
                text = await ocr_image_bytes(img, "image/jpeg")
                content_list.append({"type": "text", "page_idx": i, "bbox": [0, 0, 1000, 1000], "text": text})
        await asyncio.gather(*(worker(i, img) for i, img in enumerate(images)))
        content_list.sort(key=lambda x: x["page_idx"])
        md_content = "\n\n".join(c["text"] for c in content_list)
    elif ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif"):
        text = ""
        if os.environ.get("OCRIA_NANO", "1") == "1":
            try:
                text = await ocria_parse(filename, data)
            except Exception as e:
                print("ocria image failed, falling back to VLM:", e, flush=True)
        script = _detect_script(text)
        need_syriac = (not text) or script == "syriac" or _looks_syriac_text(text)
        if not need_syriac and script in ("latin", "unknown"):
            # OCRia misreads Syriac as Latin nonsense; the Syriac engines produce
            # a much higher Syriac character ratio on the same image.
            try:
                import syriac_ocr
                syr_text, _ = await asyncio.to_thread(syriac_ocr.ocr_syriac_best, data)
                if syr_text and _syriac_ratio(syr_text) >= 0.6 and _syriac_ratio(text) < 0.2:
                    text = syr_text
            except Exception as e:
                print("syriac compare failed:", e, flush=True)
        if need_syriac:
            syr = await asyncio.to_thread(_try_syriac_ocr, data, filename)
            if _looks_syriac_text(syr) or not text:
                text = syr or text
        if not text or _ocr_confidence(text) < 0.35:
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif", "bmp": "image/bmp", "tiff": "image/tiff", "tif": "image/tiff"}[ext[1:]]
            try:
                vlm = await ocr_image_bytes(data, mime)
                if _ocr_confidence(vlm) >= _ocr_confidence(text):
                    text = vlm
            except Exception as e:
                print("vlm fallback failed:", e, flush=True)
        md_content = text
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": text, "confidence": round(_ocr_confidence(text), 3), "script": _detect_script(text)}]
    elif ext == ".docx":
        md_content = await asyncio.to_thread(docx_to_text, data)
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    elif ext == ".pptx":
        md_content = await asyncio.to_thread(pptx_to_text, data)
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    elif ext == ".xlsx":
        md_content = await asyncio.to_thread(xlsx_to_text, data)
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    elif ext in (".html", ".htm"):
        md_content = strip_html(data.decode("utf-8", errors="replace"))
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    elif ext == ".csv":
        md_content = csv_to_text(data, ",")
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    elif ext == ".tsv":
        md_content = csv_to_text(data, "\t")
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    else:
        md_content = data.decode("utf-8", errors="replace")
        content_list = [{"type": "text", "page_idx": 0, "bbox": [0, 0, 1000, 1000], "text": md_content}]
    return {"md_content": md_content, "images": {}, "content_list": content_list}


@app.get("/health")
def health():
    return {"ok": True, "service": "vlm-ocr", "gate_limit": gate.limit, "ocria_nano": os.environ.get("OCRIA_NANO", "1") == "1", "syriac_ocr": True}


@app.post("/file_parse")
async def file_parse(
    files: List[UploadFile] = File(...),
    parse_method: str = Form("auto"),
    backend: str = Form("pipeline"),
    return_content_list: str = Form("true"),
    return_images: str = Form("false"),
):
    results = {}
    for f in files:
        data = await f.read()
        try:
            results[f.filename] = await parse_one(f.filename or "file", data)
        except Exception as e:
            results[f.filename] = {"md_content": "", "images": {}, "content_list": [], "error": str(e)}
    return {"results": results}
