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

# Detect multi-page layout
max_page = max((d.get("page_index") or 1) for d in dishes)
N_COLS = max(1, min(max_page, 4))  # cap at 4 columns

# Group dishes by page_index then by category within each page
def group_by_category(dish_list):
    grouped = OrderedDict()
    for d in dish_list:
        cat = (d.get("category") or "").strip().upper() or "OTHER"
        grouped.setdefault(cat, []).append(d)
    return grouped

if N_COLS == 1:
    col_dishes = [dishes]
else:
    col_dishes = []
    for col in range(1, N_COLS + 1):
        page_dishes = [d for d in dishes if (d.get("page_index") or 1) == col]
        col_dishes.append(page_dishes)

col_grouped = [group_by_category(cd) for cd in col_dishes]

# Restaurant banner (top, optional)
restaurant = (recognized.get("restaurant") or {})
restaurant_name = restaurant.get("name") or ""
restaurant_blurb = restaurant.get("blurb") or ""
HAS_BANNER = bool(restaurant_blurb)
BANNER_H = 100 if HAS_BANNER else 0

# Canvas layout constants
W = 1280
TOP = 200 + BANNER_H
BOTTOM = 60
LEFT_MARGIN = 60
RIGHT_MARGIN = 60
COL_GAP = 40  # gap between columns (used as divider space)

SECTION_HEADER_H = 80
ROW_H = 330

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

# Smaller fonts for multi-column mode
G_NAME_SM  = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 26)
G_EN_SM    = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 16)
G_PRICE_SM = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 22)
H_ZH_SM   = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)
H_REASON_SM = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 15, index=0)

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


def compute_col_height(grouped_col):
    """Compute the pixel height needed for one column's content (below TOP)."""
    n_cats = len(grouped_col)
    n_dishes = sum(len(v) for v in grouped_col.values())
    return n_cats * SECTION_HEADER_H + n_dishes * ROW_H


def draw_col(canvas, draw, grouped_col, col_dishes_list, x_start, col_w, y_start, multi_col):
    """Draw one column of categories+dishes starting at (x_start, y_start).
    Returns the y position after the last dish row.
    """
    if multi_col:
        img_sz = 150
        name_font = G_NAME_SM
        en_font   = G_EN_SM
        price_font = G_PRICE_SM
        zh_font   = H_ZH_SM
        reason_font = H_REASON_SM
        star_font = H_REASON_SM
        en_max_chars = 35
        wrap_n_zh = 22
    else:
        img_sz = 230
        name_font = G_NAME
        en_font   = G_EN
        price_font = G_PRICE
        zh_font   = H_ZH
        reason_font = H_REASON
        star_font = H_STAR
        en_max_chars = 60
        wrap_n_zh = 32

    text_x = x_start + img_sz + 20
    right_x = x_start + col_w  # right edge for price

    y_cursor = y_start

    for cat, cat_dishes in grouped_col.items():
        # Category header — centered within column
        cat_cx = x_start + col_w // 2
        draw.text((cat_cx, y_cursor + 32), cat, font=G_SECTION,
                  anchor="mm", fill="#1a1a1a")
        rule_half = min(80, col_w // 4)
        draw.line((cat_cx - rule_half, y_cursor + 62,
                   cat_cx + rule_half, y_cursor + 62),
                  fill="#9A8B6A", width=1)
        y_cursor += SECTION_HEADER_H

        for di, dish in enumerate(cat_dishes):
            i = dishes.index(dish)
            y = y_cursor
            warnings = dish.get("personal_warnings") or []

            # Image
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
                    dimg = dimg.resize((img_sz, img_sz), Image.LANCZOS)
                    canvas.paste(dimg, (x_start, y + 25))
                except Exception as e:
                    print(f"  ! failed to load {img_path}: {e}")
            else:
                draw.rectangle(
                    (x_start, y + 25, x_start + img_sz, y + 25 + img_sz),
                    outline="#bbb", width=2
                )
                draw.text(
                    (x_start + img_sz // 2, y + 25 + img_sz // 2),
                    "图\n生成中",
                    font=H_REASON, anchor="mm", fill="#999", align="center"
                )

            # Dish name — truncate to fit column in multi-col mode
            name = dish.get("name", "")
            if multi_col and len(name) > 28:
                name = name[:27] + "…"
            draw.text((text_x, y + 30), name, font=name_font, fill="#1a1a1a")

            # Stars + personalization
            recommend = dish.get("recommend") or 0
            if recommend:
                stars = "★" * int(recommend) + "☆" * (5 - int(recommend))
                draw.text((text_x, y + 70), stars, font=star_font, fill="#C85A3A")
                reasons = dish.get("personal_reasons") or []
                if reasons and not multi_col:
                    tag = "  · " + "; ".join(reasons[:2])
                    draw.text((text_x + 150, y + 73), tag,
                              font=reason_font, fill="#6B8E5A")

            # English summary
            summary_en = (dish.get("summary_en") or "").strip()
            if summary_en:
                en_lines = wrap_en(summary_en, max_chars=en_max_chars)
                for li, line in enumerate(en_lines[:2]):
                    draw.text((text_x, y + 100 + li * 22), line,
                              font=en_font, fill="#555")

            # Chinese summary
            summary_zh = (dish.get("summary_zh") or "").strip()
            if summary_zh:
                draw.text((text_x, y + 150), summary_zh,
                          font=zh_font, fill="#1a1a1a")

            # Structured tasting fields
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
                    draw.text((text_x, y + 185), line1,
                              font=reason_font, fill="#6B8E5A")
                if ingredient_highlight and not is_cliche(ingredient_highlight):
                    draw.text((text_x, y + 207), ingredient_highlight,
                              font=reason_font, fill="#5C5040")
                if experience_tip and not is_cliche(experience_tip):
                    draw.text((text_x, y + 228), experience_tip,
                              font=reason_font, fill="#5C5040")
            else:
                reason = (dish.get("recommend_reason") or "").strip()
                if reason:
                    lines = []
                    s = reason
                    while s and len(lines) < 2:
                        if len(s) <= wrap_n_zh:
                            lines.append(s); s = ""
                        else:
                            lines.append(s[:wrap_n_zh]); s = s[wrap_n_zh:]
                    if s:
                        lines[1] = lines[1][:wrap_n_zh - 1] + "…"
                    for li, line in enumerate(lines):
                        draw.text((text_x, y + 185 + li * 20), line,
                                  font=reason_font, fill="#888")

            # Warning text (red)
            if warnings:
                warn_text = " · ".join(warnings[:2])
                draw.text((text_x, y + 270), warn_text,
                          font=H_WARN, fill="#B85C38")

            # Price (right-aligned within column)
            price = dish.get("price")
            currency = dish.get("currency", "")
            if price is not None:
                ps = (
                    f"{int(price)},{round((price - int(price)) * 100):02d}"
                    if isinstance(price, float) and price != int(price)
                    else f"{int(price)}"
                )
                sym = CURRENCY_SYMBOL.get(currency, currency)
                label = f"{sym} {ps}" if sym else ps
                draw.text((right_x, y + 45), label,
                          font=price_font, anchor="rm", fill="#1a1a1a")

            # Dotted divider between dishes in same category
            if di < len(cat_dishes) - 1:
                div_y = y + ROW_H - 6
                for dx in range(x_start, x_start + col_w, 6):
                    draw.ellipse((dx, div_y, dx + 2, div_y + 2), fill="#999")

            y_cursor += ROW_H

    return y_cursor


# Compute canvas height
if N_COLS == 1:
    col_heights = [compute_col_height(col_grouped[0])]
else:
    col_heights = [compute_col_height(cg) for cg in col_grouped]

content_H = max(col_heights) if col_heights else ROW_H
H = TOP + content_H + BOTTOM

canvas = Image.new("RGB", (W, H), "#FFFFFF")
draw = ImageDraw.Draw(canvas)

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

# ----- Draw columns -----
if N_COLS == 1:
    # Single column — original layout
    col_w = W - LEFT_MARGIN - RIGHT_MARGIN
    draw_col(canvas, draw, col_grouped[0], col_dishes[0],
             LEFT_MARGIN, col_w, TOP, multi_col=False)
else:
    # Multi-column layout
    usable_w = W - LEFT_MARGIN - RIGHT_MARGIN - (N_COLS - 1) * COL_GAP
    col_w = usable_w // N_COLS

    for col_idx in range(N_COLS):
        x_start = LEFT_MARGIN + col_idx * (col_w + COL_GAP)

        # Draw vertical dashed divider before each column except the first
        if col_idx > 0:
            div_x = x_start - COL_GAP // 2
            for dy in range(TOP, TOP + content_H, 10):
                draw.line((div_x, dy, div_x, dy + 5), fill="#cccccc", width=1)

        draw_col(canvas, draw, col_grouped[col_idx], col_dishes[col_idx],
                 x_start, col_w, TOP, multi_col=True)

out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
n_categories_total = sum(len(cg) for cg in col_grouped)
N_total = sum(len(cd) for cd in col_dishes)
print(f"Saved compiled menu: {out}")
print(f"  Size: {W}x{H}  ·  {N_COLS} columns  ·  {n_categories_total} categories  ·  {N_total} dishes")
