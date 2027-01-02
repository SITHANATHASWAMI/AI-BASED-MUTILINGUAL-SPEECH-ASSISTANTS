"""Layout-preserving in-place image/photo translator (Google Lens style inside PDF).

Uses Gemini Vision to detect text phrases with normalized [ymin, xmin, ymax, xmax]
bounding boxes (0–1000) and translate them in one shot, cleanly masks only the
replaced English text using the sampled surrounding image background color (keeping
100% of artwork, clocks, logos, photos, diagrams, and decorative numbers like '2027'
untouched), and renders HarfBuzz-shaped Noto Sans Indic vector text directly into
each exact bounding box in a 1-page PDF.
"""

from __future__ import annotations

import base64
import html as _html
import json
import mimetypes
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from modules.module1_voice_ai.backend.gemini_client import generate_with_media
from modules.module1_voice_ai.backend.translator import resolve_language_metadata

FONTS_DIR = Path(__file__).resolve().parent / "fonts"

_SKIP_IMAGE_TEXT_RE = re.compile(
    r"^[\s\d\./\\\-:|,;()\[\]{}+=*#•–—_√✓✔&@%]+$"
    r"|^@[\w.\-]+$"
    r"|^\d{4}$",
    re.IGNORECASE,
)


def _should_skip_phrase(text: str) -> bool:
    t = (text or "").strip()
    if not t or len(t) < 2:
        return True
    if _SKIP_IMAGE_TEXT_RE.match(t):
        return True
    return sum(1 for ch in t if ch.isalpha()) < 2


def _build_font_css(target_lang: str, sample_text: str = "") -> Tuple[str, List[str]]:
    short = (target_lang or "").split("-")[0].lower()
    script_files = [
        ("NotoSansTamil", "NotoSansTamil-Regular.ttf", "NotoSansTamil-Bold.ttf", "ta", lambda c: "\u0B80" <= c <= "\u0BFF"),
        ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf", "hi", lambda c: "\u0900" <= c <= "\u097F"),
        ("NotoSansTelugu", "NotoSansTelugu-Regular.ttf", None, "te", lambda c: "\u0C00" <= c <= "\u0C7F"),
        ("NotoSansKannada", "NotoSansKannada-Regular.ttf", None, "kn", lambda c: "\u0C80" <= c <= "\u0CFF"),
        ("NotoSansBengali", "NotoSansBengali-Regular.ttf", None, "bn", lambda c: "\u0980" <= c <= "\u09FF"),
    ]
    faces: List[str] = []
    families: List[str] = []

    latin = FONTS_DIR / "NotoSans-Regular.ttf"
    if latin.exists():
        faces.append('@font-face { font-family: "NotoSans"; font-weight: 400; src: url("NotoSans-Regular.ttf"); }')
        if (FONTS_DIR / "NotoSans-Bold.ttf").exists():
            faces.append('@font-face { font-family: "NotoSans"; font-weight: 700; src: url("NotoSans-Bold.ttf"); }')
        families.append('"NotoSans"')

    for fam, reg_f, bold_f, code, pred in script_files:
        if (FONTS_DIR / reg_f).exists() and (code == short or (sample_text and any(pred(ch) for ch in sample_text))):
            faces.append(f'@font-face {{ font-family: "{fam}"; font-weight: 400; src: url("{reg_f}"); }}')
            if bold_f and (FONTS_DIR / bold_f).exists():
                faces.append(f'@font-face {{ font-family: "{fam}"; font-weight: 700; src: url("{bold_f}"); }}')
            families.append(f'"{fam}"')

    families.append("sans-serif")
    return "\n".join(faces), families


def _sample_bg_color(img: Any, box: Tuple[int, int, int, int]) -> Tuple[int, int, int]:
    """Sample median background RGB from a thin perimeter ring around the text box."""
    w, h = img.size
    x0, y0, x1, y1 = box
    samples: List[Tuple[int, int, int]] = []
    pad = 4
    # Top & bottom strips just outside box
    for y in (max(0, y0 - pad), min(h - 1, y1 + pad)):
        for x in range(max(0, x0), min(w, x1), max(1, (x1 - x0) // 16)):
            samples.append(img.getpixel((x, y))[:3])
    # Left & right strips
    for x in (max(0, x0 - pad), min(w - 1, x1 + pad)):
        for y in range(max(0, y0), min(h, y1), max(1, (y1 - y0) // 10)):
            samples.append(img.getpixel((x, y))[:3])
    if not samples:
        return (255, 255, 255)
    # Use upper-median luminance pixels to avoid accidentally sampling dark borders/text
    samples.sort(key=lambda rgb: 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
    trim = samples[len(samples) // 3 : max(len(samples) // 3 + 1, (len(samples) * 5) // 6)]
    r = sorted(p[0] for p in trim)[len(trim) // 2]
    g = sorted(p[1] for p in trim)[len(trim) // 2]
    b = sorted(p[2] for p in trim)[len(trim) // 2]
    return (int(r), int(g), int(b))


def _contrast_text_color(bg_rgb: Tuple[int, int, int], hint_hex: str = "") -> str:
    lum = 0.299 * bg_rgb[0] + 0.587 * bg_rgb[1] + 0.114 * bg_rgb[2]
    if hint_hex and re.match(r"^#[0-9a-fA-F]{6}$", hint_hex):
        hr = int(hint_hex[1:3], 16)
        hg = int(hint_hex[3:5], 16)
        hb = int(hint_hex[5:7], 16)
        hlum = 0.299 * hr + 0.587 * hg + 0.114 * hb
        if abs(lum - hlum) >= 75:
            return hint_hex
    return "#141414" if lum > 140 else "#ffffff"


def _detect_and_translate_regions(
    image_path: Path,
    target_lang: str,
    source_lang: str = "auto",
) -> Optional[List[Dict[str, Any]]]:
    """Ask Gemini Vision for grouped text regions with [ymin, xmin, ymax, xmax] (0-1000) + translation."""
    meta = resolve_language_metadata(target_lang)
    target_name = meta["name"]
    code = meta["code"]
    mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
    data = image_path.read_bytes()

    prompt = (
        f"Detect every distinct readable text phrase or label in this image and translate translatable phrases into natural {target_name} ({code}).\n"
        f"IMPORTANT RULES:\n"
        f"- Group ALL lines of the SAME visual phrase into ONE tight box covering line 1 through the last line completely (e.g., BOTH 'Dreams' AND 'Come True' inside one box; BOTH 'Financial' AND 'Prosperity' inside one box; BOTH 'Good' AND 'Health' inside one box).\n"
        f"- Keep brand handles, watermarks, standalone numbers/years (like '2027', '@G STELLA GEORGE', 'ShareChat', '1st Trend Lifestyle'), and huge decorative 3D/metallic/embossed centerpiece script words (like silver 3D 'Happy' above '2027') untouched with \"translate\": false.\n"
        f"- Return tightly fitting bounding boxes [ymin, xmin, ymax, xmax] as integers on a 0..1000 scale.\n"
        f"- Return ONLY a valid JSON array (no markdown commentary), each object strictly having keys:\n"
        f'  {{"text": "original phrase", "translated": "translated phrase", "box_2d": [ymin, xmin, ymax, xmax], "translate": true, "align": "center", "bold": true, "color": "#111111"}}\n'
    )
    last_err = ""
    for attempt in range(2):
        try:
            use_prompt = prompt if attempt == 0 else prompt + "\nREMINDER: Output strictly valid JSON array only, no extra text."
            raw = generate_with_media(
                use_prompt,
                data=data,
                mime_type=mime,
                timeout=24.0 if attempt == 0 else 22.0,
            )
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            print(f"Gemini Vision region detection attempt {attempt + 1} failed: {last_err}")
            continue
        if not raw:
            last_err = "Empty Gemini Vision response"
            continue

        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        arr = None
        try:
            arr = json.loads(cleaned)
        except Exception:
            m = re.search(r"\[[\s\S]*\]", cleaned)
            if m:
                try:
                    arr = json.loads(m.group(0))
                except Exception as je:
                    last_err = f"JSON parse error: {je}"
        if isinstance(arr, list) and arr:
            valid = [
                item for item in arr
                if isinstance(item, dict)
                and isinstance(item.get("box_2d"), list)
                and len(item["box_2d"]) == 4
            ]
            if valid:
                return valid
        last_err = "Gemini Vision returned no valid box_2d entries"
    print(f"Gemini Vision region detection exhausted retries: {last_err}")
    return None


def translate_image_in_place(
    *,
    source_image_path: Path,
    output_pdf_path: Path,
    target_lang: str,
    source_lang: str = "auto",
) -> Optional[Dict[str, Any]]:
    """Create a 1-page PDF preserving the exact photo/artwork with translated phrases in place."""
    try:
        import pymupdf as fitz
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return None

    if not source_image_path.exists():
        return None

    regions = _detect_and_translate_regions(source_image_path, target_lang, source_lang)
    if not regions:
        return None

    img = Image.open(source_image_path).convert("RGB")
    w, h = img.size

    # Keep a soft feathered mask copy of the background so replaced English text blends smoothly
    masked_img = img.copy()
    mask_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(mask_layer)

    render_items: List[Dict[str, Any]] = []
    phrase_lines: List[str] = []

    for reg in regions:
        orig_text = str(reg.get("text") or "").strip()
        trans_text = str(reg.get("translated") or orig_text).strip()
        should_tr = bool(reg.get("translate", True)) and not _should_skip_phrase(orig_text)

        # Always collect readable phrases cleanly (no broken 1-word-per-line list!)
        if trans_text:
            phrase_lines.append(trans_text if should_tr else orig_text)

        if not should_tr or not trans_text:
            continue
        # Skip replacing huge ornate 3D centerpiece script covering >11% height & >38% width (keep art intact)
        ymin, xmin, ymax, xmax = [int(max(0, min(1000, float(v)))) for v in reg["box_2d"]]
        if ymax <= ymin or xmax <= xmin:
            continue
        if (ymax - ymin) > 110 and (xmax - xmin) > 380:
            continue

        x0 = int(xmin * w / 1000)
        y0 = int(ymin * h / 1000)
        x1 = int(xmax * w / 1000)
        y1 = int(ymax * h / 1000)
        if x1 - x0 < 12 or y1 - y0 < 10:
            continue

        bg_rgb = _sample_bg_color(img, (x0, y0, x1, y1))
        text_color = _contrast_text_color(bg_rgb, str(reg.get("color") or ""))

        # Paint 100% opaque rounded mask (slight blur softens outer edge only -> zero ghost text!)
        pad_x = max(5, int((x1 - x0) * 0.08))
        pad_y = max(4, int((y1 - y0) * 0.10))
        rx0, ry0 = max(0, x0 - pad_x), max(0, y0 - pad_y)
        rx1, ry1 = min(w - 1, x1 + pad_x), min(h - 1, y1 + pad_y)
        radius = min(14, max(4, (ry1 - ry0) // 4))
        draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=radius, fill=(*bg_rgb, 255))

        render_items.append({
            "orig": orig_text,
            "text": trans_text,
            "rect": (rx0, ry0, rx1, ry1),
            "bg_rgb": bg_rgb,
            "color": text_color,
            "align": reg.get("align") if reg.get("align") in {"left", "center", "right"} else "center",
            "bold": bool(reg.get("bold", True)),
        })

    if not render_items:
        return None

    # Light 1.4px edge feather keeps center 100% opaque (zero English ghosting underneath!)
    soft_mask = mask_layer.filter(ImageFilter.GaussianBlur(radius=1.4))
    masked_img = Image.alpha_composite(masked_img.convert("RGBA"), soft_mask)
    # Re-stamp core interior fully opaque so thin serif strokes never bleed through
    core_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    core_draw = ImageDraw.Draw(core_layer)
    for it in render_items:
        rx0, ry0, rx1, ry1 = it["rect"]
        rad = min(12, max(3, (ry1 - ry0) // 4))
        core_draw.rounded_rectangle([rx0 + 2, ry0 + 2, rx1 - 2, ry1 - 2], radius=rad, fill=(*it["bg_rgb"], 255))
    masked_img = Image.alpha_composite(masked_img, core_layer).convert("RGB")

    # Save cleaned background photo to a temp JPEG buffer in memory
    import io
    buf = io.BytesIO()
    masked_img.save(buf, format="JPEG", quality=92)
    bg_bytes = buf.getvalue()

    # Build 1-page PDF matching exact photo aspect ratio (scale longest edge to ~792pt)
    scale = 792.0 / max(w, h)
    page_w = w * scale
    page_h = h * scale

    doc = fitz.open()
    page = doc.new_page(width=page_w, height=page_h)
    page.insert_image(fitz.Rect(0, 0, page_w, page_h), stream=bg_bytes)

    combined_sample = " ".join(it["text"] for it in render_items)
    font_face_css, fam_list = _build_font_css(target_lang, combined_sample)
    font_family_css = ", ".join(fam_list)
    archive = fitz.Archive(str(FONTS_DIR)) if FONTS_DIR.exists() else None

    short = (target_lang or "").split("-")[0].lower()
    is_indic = short in {"ta", "hi", "te", "kn", "bn", "ml", "mr"}

    for it in render_items:
        rx0, ry0, rx1, ry1 = it["rect"]
        # Give slight horizontal margin inside the mask so Indic words sit nicely centered
        pdf_rect = fitz.Rect(
            max(2.0, rx0 * scale - 2.0),
            max(2.0, ry0 * scale - 1.0),
            min(page_w - 2.0, rx1 * scale + 2.0),
            min(page_h - 2.0, ry1 * scale + 2.0),
        )
        box_h = pdf_rect.height
        words = max(1, len(it["text"].split()))
        lines_est = 2 if words >= 2 else 1
        base_fs = max(7.0, min(20.0, (box_h / (lines_est * 1.48)) * (0.86 if is_indic else 0.94)))
        est_text_h = lines_est * base_fs * 1.25
        v_pad = max(0.0, (box_h - est_text_h) / 2.0)
        weight = "700" if it["bold"] else "400"
        escaped = _html.escape(it["text"])
        css = (
            f"{font_face_css}\n"
            f"html, body {{ margin: 0; padding: 0; width: 100%; height: 100%; }}\n"
            f"body {{ padding-top: {v_pad:.1f}pt; font-family: {font_family_css}; font-size: {base_fs:.1f}pt; font-weight: {weight}; "
            f"line-height: 1.22; color: {it['color']}; text-align: {it['align']}; }}"
        )
        try:
            page.insert_htmlbox(
                pdf_rect,
                f"<div>{escaped}</div>",
                css=css,
                archive=archive,
                scale_low=0.35,
            )
        except Exception as ie:
            print(f"Image insert_htmlbox warning: {ie}")

    try:
        doc.subset_fonts()
    except Exception as se:
        print(f"Image subset_fonts warning: {se}")

    doc.save(str(output_pdf_path), garbage=4, deflate=True, clean=True)
    doc.close()

    size_bytes = output_pdf_path.stat().st_size
    data_b64 = base64.b64encode(output_pdf_path.read_bytes()).decode("ascii") if size_bytes <= 2_600_000 else None

    return {
        "format": "pdf",
        "filename": output_pdf_path.name,
        "path": str(output_pdf_path),
        "size_bytes": size_bytes,
        "font_used": f"PyMuPDF Photo HarfBuzz ({', '.join(f.strip(chr(34)) for f in fam_list[:2])})",
        "unicode_pdf": True,
        "harfbuzz_shaped": True,
        "layout_preserved": True,
        "tokens_locked": True,
        "blocks_translated": len(render_items),
        "translated_text": "\n".join(phrase_lines),
        "engine_used": "gemini:vision-photo-layout",
        "mime_type": "application/pdf",
        "data_base64": data_b64,
        "url": "",
    }
