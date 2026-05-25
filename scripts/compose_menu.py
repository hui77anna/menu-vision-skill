"""仿原 SPECIALS 菜单版式 v2：左图 + 中英双语 + 推荐语 + 星级 + 右价 + 虚线分隔.

Usage: python3 compose_menu.py <work_dir>
  work_dir contains: recognize.json + dish_{i}_*.png/jpg
  output: <work_dir>/menu_compiled.png
"""
from PIL import Image, ImageDraw, ImageFont
import json, glob, os, sys, textwrap

TMPDIR = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MV_WORK_DIR", ".")
recognized = json.load(open(f"{TMPDIR}/recognize.json"))
dishes = recognized["dishes"]
N = len(dishes)

# Restaurant banner: shown only when restaurant.blurb is present (high-confidence identify)
restaurant = (recognized.get("restaurant") or {})
restaurant_name = restaurant.get("name") or ""
restaurant_blurb = restaurant.get("blurb") or ""  # Claude fills this via WebSearch step
HAS_BANNER = bool(restaurant_blurb)
BANNER_H = 100 if HAS_BANNER else 0

# Canvas
W = 1280
ROW_H = 330  # added 30px so recommend-reason (2 lines) + warning don't overlap
TOP = 200 + BANNER_H
BOTTOM = 60
H = TOP + N * ROW_H + BOTTOM

canvas = Image.new("RGB", (W, H), "#FFFFFF")
draw = ImageDraw.Draw(canvas)


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def ttc_font(path, size, index=0):
    try:
        return ImageFont.truetype(path, size, index=index)
    except Exception:
        return ImageFont.load_default()


# Serif italic for elegance
G_NAME    = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 34)
G_EN      = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 20)
G_PRICE   = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 28)
G_TITLE   = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
# Star glyph (U+2605) is missing in Georgia.ttf — must use a CJK font that includes it
H_STAR    = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 22, index=0)
H_ZH      = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 22, index=0)
H_REASON  = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)
H_WARN    = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)

CURRENCY_SYMBOL = {"EUR": "€", "CNY": "¥", "USD": "$", "GBP": "£", "JPY": "¥"}

# Title
title = "S P E C I A L S"
draw.text((W // 2, 95), title, font=G_TITLE, anchor="mm", fill="#1a1a1a")
draw.line((90, 155, W - 90, 155), fill="#1a1a1a", width=2)

# Restaurant banner (between top line and first dish) — only if blurb set
if HAS_BANNER:
    banner_y = 175
    # Restaurant name in italic serif, centered
    if restaurant_name:
        G_REST = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 28)
        draw.text((W // 2, banner_y + 5), restaurant_name, font=G_REST, anchor="mm", fill="#1a1a1a")
        banner_y += 30
    # Blurb in Hiragino. Smart wrap: avoid breaking inside an ASCII word.
    H_BLURB = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)
    blurb_wrap = 38

    def _smart_wrap(text, n):
        """Wrap CJK-mixed text at n chars/line, but never break an ASCII word."""
        lines = []
        s = text
        while s:
            if len(s) <= n:
                lines.append(s); break
            cut = n
            # If cutting inside an ASCII word, back up to the previous space
            if s[cut - 1].isascii() and not s[cut - 1].isspace() \
               and cut < len(s) and s[cut].isascii() and not s[cut].isspace():
                back = cut
                while back > 0 and (s[back - 1].isascii() and not s[back - 1].isspace()):
                    back -= 1
                if back > 0:
                    cut = back
            lines.append(s[:cut].rstrip())
            s = s[cut:].lstrip()
        return lines

    blurb_lines = _smart_wrap(restaurant_blurb, blurb_wrap)[:2]
    for li, line in enumerate(blurb_lines):
        draw.text((W // 2, banner_y + 15 + li * 24), line,
                  font=H_BLURB, anchor="mm", fill="#5C5040")

# Image / layout dimensions
IMG_SIZE = 230
LEFT_MARGIN = 60
TEXT_X = LEFT_MARGIN + IMG_SIZE + 40
RIGHT_MARGIN = 60


def wrap_zh(text, max_chars):
    """Wrap Chinese text by character count, returning lines."""
    if not text:
        return []
    return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]


def wrap_en(text, max_chars):
    """Wrap English text by word, returning lines."""
    if not text:
        return []
    return textwrap.wrap(text, width=max_chars)


for i, dish in enumerate(dishes):
    y = TOP + i * ROW_H

    # ----- Image (left) -----
    img_path = None
    for ext in ("png", "jpg", "jpeg"):
        for f in glob.glob(f"{TMPDIR}/dish_{i}_*.{ext}"):
            img_path = f
            break
        if img_path:
            break

    warnings = dish.get("personal_warnings") or []

    if img_path:
        try:
            dimg = Image.open(img_path).convert("RGB")
            dimg = dimg.resize((IMG_SIZE, IMG_SIZE), Image.LANCZOS)
            canvas.paste(dimg, (LEFT_MARGIN, y + 25))
        except Exception as e:
            print(f"  ! failed to load {img_path}: {e}")
    else:
        draw.rectangle(
            (LEFT_MARGIN, y + 25, LEFT_MARGIN + IMG_SIZE, y + 25 + IMG_SIZE),
            outline="#bbb", width=2
        )
        draw.text(
            (LEFT_MARGIN + IMG_SIZE // 2, y + 25 + IMG_SIZE // 2),
            "图\n生成中",
            font=H_REASON, anchor="mm", fill="#999", align="center"
        )

    # ----- Text column (right of image) -----
    text_max_w = W - TEXT_X - RIGHT_MARGIN - 110  # reserve space for price on the right
    text_max_w_full = W - TEXT_X - RIGHT_MARGIN

    # 1. Dish name (original language, italic serif)
    name = dish.get("name", "")
    draw.text((TEXT_X, y + 30), name, font=G_NAME, fill="#1a1a1a")

    # 2. Stars (always shown). Use Hiragino so ★/☆ glyphs actually render.
    recommend = dish.get("recommend") or 0
    if recommend:
        stars = "★" * int(recommend) + "☆" * (5 - int(recommend))
        draw.text((TEXT_X, y + 75), stars, font=H_STAR, fill="#C85A3A")
        # Personalization adjustment tag (green for matches, low contrast)
        reasons = dish.get("personal_reasons") or []
        if reasons:
            tag = "  · " + "; ".join(reasons[:2])
            draw.text(
                (TEXT_X + 150, y + 78), tag,
                font=H_REASON, fill="#6B8E5A"
            )

    # Warning text (muted brick-red, small, no emoji — matches typographic palette)
    # Pushed below the 2-line reason block (which ends near y+258) to avoid overlap
    if warnings:
        warn_text = " · ".join(warnings[:2])
        draw.text(
            (TEXT_X, y + 282), warn_text,
            font=H_WARN, fill="#B85C38"
        )

    # 3. English summary (italic, mid-tone)
    summary_en = (dish.get("summary_en") or "").strip()
    if summary_en:
        en_lines = wrap_en(summary_en, max_chars=60)
        for li, line in enumerate(en_lines[:2]):
            draw.text((TEXT_X, y + 110 + li * 26), line, font=G_EN, fill="#555")

    # 4. Chinese summary (Hiragino, slightly darker)
    summary_zh = (dish.get("summary_zh") or "").strip()
    if summary_zh:
        draw.text((TEXT_X, y + 168), summary_zh, font=H_ZH, fill="#1a1a1a")

    # 5. Recommend reason (small italic gray, wrap to 2 lines)
    reason = (dish.get("recommend_reason") or "").strip()
    if reason:
        # Wrap to 2 lines, each ~32 Chinese chars
        wrap_n = 32
        lines = []
        s = reason
        while s and len(lines) < 2:
            if len(s) <= wrap_n:
                lines.append(s)
                s = ""
            else:
                lines.append(s[:wrap_n])
                s = s[wrap_n:]
        # Truncate with ellipsis if more
        if s:
            lines[1] = lines[1][:wrap_n - 1] + "…"
        for li, line in enumerate(lines):
            draw.text((TEXT_X, y + 210 + li * 24), line, font=H_REASON, fill="#888")

    # ----- Price (right-aligned, top) -----
    price = dish.get("price")
    currency = dish.get("currency", "")
    if price:
        ps = (
            f"{int(price)},{round((price - int(price)) * 100):02d}"
            if isinstance(price, float)
            else f"{price},00"
        )
        sym = CURRENCY_SYMBOL.get(currency, currency)
        label = f"{sym} {ps}" if sym else ps
        draw.text(
            (W - RIGHT_MARGIN, y + 45), label,
            font=G_PRICE, anchor="rm", fill="#1a1a1a"
        )

    # ----- Dotted divider (between rows) -----
    if i < N - 1:
        for dx in range(LEFT_MARGIN, W - RIGHT_MARGIN, 6):
            draw.ellipse((dx, y + ROW_H - 6, dx + 2, y + ROW_H - 4), fill="#999")

out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
print(f"Saved compiled menu: {out}")
print(f"  Size: {W}x{H}")
