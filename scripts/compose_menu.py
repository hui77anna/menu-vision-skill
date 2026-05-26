"""Compose menu image: per-category sections, dish rows with bilingual info + tasting fields.

Usage: python3 compose_menu.py <work_dir>
  work_dir contains: recognize.json + dish_{i}_*.png/jpg
  output: <work_dir>/menu_compiled.png
"""
from PIL import Image, ImageDraw, ImageFont
import json, glob, os, sys, textwrap
from collections import OrderedDict

TMPDIR = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MV_WORK_DIR", ".")
recognized = json.load(open(f"{TMPDIR}/recognize.json"))
dishes = recognized["dishes"]
N = len(dishes)

# Group dishes by category (preserves source-menu structure)
grouped = OrderedDict()
for d in dishes:
    cat = (d.get("category") or "").strip().upper() or "OTHER"
    grouped.setdefault(cat, []).append(d)
n_categories = len(grouped)

# Restaurant banner (top, optional)
restaurant = (recognized.get("restaurant") or {})
restaurant_name = restaurant.get("name") or ""
restaurant_blurb = restaurant.get("blurb") or ""
HAS_BANNER = bool(restaurant_blurb)
BANNER_H = 100 if HAS_BANNER else 0

# Canvas
W = 1280
ROW_H = 330
SECTION_HEADER_H = 80
TOP = 200 + BANNER_H
BOTTOM = 60
H = TOP + n_categories * SECTION_HEADER_H + N * ROW_H + BOTTOM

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


# Fonts
G_NAME    = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 34)
G_EN      = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 20)
G_PRICE   = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 28)
G_TITLE   = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
G_SECTION = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 26)
H_STAR    = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 22, index=0)
H_ZH      = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 22, index=0)
H_REASON  = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)
H_WARN    = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)

CURRENCY_SYMBOL = {"EUR": "€", "CNY": "¥", "USD": "$", "GBP": "£", "JPY": "¥"}

CLICHE_PHRASES = [
    "完美结合", "完美组合", "完美搭配",
    "经典搭配", "经典风味", "经典风格", "经典选择",
    "趁热享用", "趁新鲜享用",
    "可根据个人", "根据个人口味",
    "口感最佳", "风味最佳",
    "适合喜欢", "适合搭配",
    "搭配更佳", "更佳",
    "值得一试",
    "层次丰富", "风味浓郁",
    "相得益彰",
]


def is_cliche(text):
    if not text:
        return True
    return any(p in text for p in CLICHE_PHRASES)


def wrap_en(text, max_chars):
    if not text:
        return []
    return textwrap.wrap(text, width=max_chars)


def smart_wrap(text, n):
    """Wrap CJK-mixed text at n chars/line, never break ASCII word."""
    lines = []
    s = text
    while s:
        if len(s) <= n:
            lines.append(s); break
        cut = n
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


# ----- Top title -----
draw.text((W // 2, 95), "M E N U", font=G_TITLE, anchor="mm", fill="#1a1a1a")
draw.line((90, 155, W - 90, 155), fill="#1a1a1a", width=2)

# ----- Restaurant banner -----
if HAS_BANNER:
    banner_y = 175
    if restaurant_name:
        G_REST = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 28)
        draw.text((W // 2, banner_y + 5), restaurant_name,
                  font=G_REST, anchor="mm", fill="#1a1a1a")
        banner_y += 30
    H_BLURB = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)
    blurb_lines = smart_wrap(restaurant_blurb, 38)[:2]
    for li, line in enumerate(blurb_lines):
        draw.text((W // 2, banner_y + 15 + li * 24), line,
                  font=H_BLURB, anchor="mm", fill="#5C5040")

# ----- Layout dimensions -----
IMG_SIZE = 230
LEFT_MARGIN = 60
TEXT_X = LEFT_MARGIN + IMG_SIZE + 40
RIGHT_MARGIN = 60

# ----- Iterate categories -----
y_cursor = TOP

for cat, cat_dishes in grouped.items():
    # Category header
    draw.text((W // 2, y_cursor + 32), cat, font=G_SECTION,
              anchor="mm", fill="#1a1a1a")
    # Decorative rule under header
    draw.line((W // 2 - 80, y_cursor + 62, W // 2 + 80, y_cursor + 62),
              fill="#9A8B6A", width=1)
    y_cursor += SECTION_HEADER_H

    # Dishes in this category
    for di, dish in enumerate(cat_dishes):
        i = dishes.index(dish)
        y = y_cursor
        warnings = dish.get("personal_warnings") or []

        # ----- Image (left) -----
        img_path = None
        for ext in ("png", "jpg", "jpeg"):
            for f in glob.glob(f"{TMPDIR}/dish_{i}_*.{ext}"):
                img_path = f
                break
            if img_path:
                break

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

        # ----- Dish name -----
        name = dish.get("name", "")
        draw.text((TEXT_X, y + 30), name, font=G_NAME, fill="#1a1a1a")

        # ----- Stars + personalization tag -----
        recommend = dish.get("recommend") or 0
        if recommend:
            stars = "★" * int(recommend) + "☆" * (5 - int(recommend))
            draw.text((TEXT_X, y + 75), stars, font=H_STAR, fill="#C85A3A")
            reasons = dish.get("personal_reasons") or []
            if reasons:
                tag = "  · " + "; ".join(reasons[:2])
                draw.text((TEXT_X + 150, y + 78), tag,
                          font=H_REASON, fill="#6B8E5A")

        # ----- English summary -----
        summary_en = (dish.get("summary_en") or "").strip()
        if summary_en:
            en_lines = wrap_en(summary_en, max_chars=60)
            for li, line in enumerate(en_lines[:2]):
                draw.text((TEXT_X, y + 110 + li * 26), line,
                          font=G_EN, fill="#555")

        # ----- Chinese summary -----
        summary_zh = (dish.get("summary_zh") or "").strip()
        if summary_zh:
            draw.text((TEXT_X, y + 168), summary_zh,
                      font=H_ZH, fill="#1a1a1a")

        # ----- Structured tasting fields (cliché-filtered) -----
        taste_keywords = dish.get("taste_keywords") or []
        texture = (dish.get("texture") or "").strip()
        ingredient_highlight = (dish.get("ingredient_highlight") or "").strip()
        experience_tip = (dish.get("experience_tip") or "").strip()
        has_structured = bool(taste_keywords or texture or ingredient_highlight or experience_tip)

        if has_structured:
            parts = []
            if taste_keywords:
                parts.append(" · ".join(taste_keywords))
            if texture:
                parts.append(texture)
            if parts:
                line1 = "  ·  ".join(parts)
                draw.text((TEXT_X, y + 210), line1,
                          font=H_REASON, fill="#6B8E5A")
            if ingredient_highlight and not is_cliche(ingredient_highlight):
                draw.text((TEXT_X, y + 236), ingredient_highlight,
                          font=H_REASON, fill="#5C5040")
            if experience_tip and not is_cliche(experience_tip):
                draw.text((TEXT_X, y + 260), experience_tip,
                          font=H_REASON, fill="#5C5040")
        else:
            reason = (dish.get("recommend_reason") or "").strip()
            if reason:
                wrap_n = 32
                lines = []
                s = reason
                while s and len(lines) < 2:
                    if len(s) <= wrap_n:
                        lines.append(s); s = ""
                    else:
                        lines.append(s[:wrap_n]); s = s[wrap_n:]
                if s:
                    lines[1] = lines[1][:wrap_n - 1] + "…"
                for li, line in enumerate(lines):
                    draw.text((TEXT_X, y + 210 + li * 24), line,
                              font=H_REASON, fill="#888")

        # ----- Warning text (red) -----
        if warnings:
            warn_text = " · ".join(warnings[:2])
            draw.text((TEXT_X, y + 290), warn_text,
                      font=H_WARN, fill="#B85C38")

        # ----- Price (right) -----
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
            draw.text((W - RIGHT_MARGIN, y + 45), label,
                      font=G_PRICE, anchor="rm", fill="#1a1a1a")

        # ----- Dotted divider (only between dishes inside same category) -----
        if di < len(cat_dishes) - 1:
            for dx in range(LEFT_MARGIN, W - RIGHT_MARGIN, 6):
                draw.ellipse(
                    (dx, y + ROW_H - 6, dx + 2, y + ROW_H - 4),
                    fill="#999"
                )

        y_cursor += ROW_H

out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
print(f"Saved compiled menu: {out}")
print(f"  Size: {W}x{H}  ·  {n_categories} categories  ·  {N} dishes")
