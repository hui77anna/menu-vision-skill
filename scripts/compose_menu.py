"""Compose menu image: 4-line dish structure (name+zh / ingredients / web review / warnings).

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
COL_GAP = 40

SECTION_HEADER_H = 80
# Single-col: 4 lines fit comfortably at ~240px; multi-col tighter at ~200px
ROW_H_SINGLE = 260
ROW_H_MULTI = 210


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


# Fonts — single-col
G_NAME    = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 34)
G_PRICE   = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 28)
G_TITLE   = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
G_SECTION = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 26)
H_ZH_NAME = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 22, index=0)  # row1 Chinese name
H_ZH      = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 20, index=0)  # row2/3 body
H_WARN    = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)  # row4 warnings

# Fonts — multi-col (smaller)
G_NAME_SM  = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 26)
G_PRICE_SM = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 22)
H_ZH_NAME_SM = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 18, index=0)
H_ZH_SM   = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 16, index=0)
H_WARN_SM = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 14, index=0)

CURRENCY_SYMBOL = {"EUR": "€", "CNY": "¥", "USD": "$", "GBP": "£", "JPY": "¥"}

RECOMMENDATION_LABEL = {
    "recommend": "推荐 ✓",
    "neutral":   "一般",
    "skip":      "跳过 ✗",
}
RECOMMENDATION_COLOR = {
    "recommend": "#4A7A3A",
    "neutral":   "#888888",
    "skip":      "#B85C38",
}


def wrap_text(text, max_chars):
    """Simple wrap for mixed CJK/ASCII text."""
    if not text:
        return []
    lines = []
    s = text
    while s:
        if len(s) <= max_chars:
            lines.append(s)
            break
        cut = max_chars
        # Don't break mid-ASCII-word
        if s[cut - 1].isascii() and not s[cut - 1].isspace() \
                and cut < len(s) and s[cut].isascii() and not s[cut].isspace():
            back = cut
            while back > 0 and s[back - 1].isascii() and not s[back - 1].isspace():
                back -= 1
            if back > 0:
                cut = back
        lines.append(s[:cut].rstrip())
        s = s[cut:].lstrip()
    return lines


def compute_col_height(grouped_col, row_h):
    n_cats = len(grouped_col)
    n_dishes = sum(len(v) for v in grouped_col.values())
    return n_cats * SECTION_HEADER_H + n_dishes * row_h


def draw_col(canvas, draw, grouped_col, x_start, col_w, y_start, multi_col):
    """Draw one column of categories+dishes. Returns y after last dish."""
    row_h = ROW_H_MULTI if multi_col else ROW_H_SINGLE

    if multi_col:
        img_sz     = 140
        name_font  = G_NAME_SM
        price_font = G_PRICE_SM
        zh_name_font = H_ZH_NAME_SM
        body_font  = H_ZH_SM
        warn_font  = H_WARN_SM
        wrap_n     = 24
        price_font = G_PRICE_SM
    else:
        img_sz     = 210
        name_font  = G_NAME
        price_font = G_PRICE
        zh_name_font = H_ZH_NAME
        body_font  = H_ZH
        warn_font  = H_WARN
        wrap_n     = 34

    text_x = x_start + img_sz + 20
    right_x = x_start + col_w

    y_cursor = y_start

    for cat, cat_dishes in grouped_col.items():
        # Category header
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

            # --- Image ---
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
                    canvas.paste(dimg, (x_start, y + 20))
                except Exception as e:
                    print(f"  ! failed to load {img_path}: {e}")
            else:
                draw.rectangle(
                    (x_start, y + 20, x_start + img_sz, y + 20 + img_sz),
                    outline="#bbb", width=2
                )
                draw.text(
                    (x_start + img_sz // 2, y + 20 + img_sz // 2),
                    "图\n生成中",
                    font=H_WARN, anchor="mm", fill="#999", align="center"
                )

            # =============================================
            # ROW 1: Original name (italic Georgia) + Chinese name (Hiragino, grey)
            # =============================================
            name_orig = dish.get("name", "")
            name_zh = (dish.get("name_zh") or "").strip()
            if multi_col and len(name_orig) > 26:
                name_orig = name_orig[:25] + "…"

            draw.text((text_x, y + 22), name_orig, font=name_font, fill="#1a1a1a")

            if name_zh:
                # Measure original name width to place zh name after it
                try:
                    bbox = draw.textbbox((0, 0), name_orig, font=name_font)
                    name_orig_w = bbox[2] - bbox[0]
                except Exception:
                    name_orig_w = len(name_orig) * (26 if multi_col else 18)
                zh_x = text_x + name_orig_w + 12
                draw.text((zh_x, y + 28), name_zh, font=zh_name_font, fill="#777777")

            # Price (right-aligned)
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
                draw.text((right_x, y + 22), label,
                          font=price_font, anchor="rm", fill="#1a1a1a")

            # =============================================
            # ROW 2: 含：[ingredients list, max 8, truncated with ...]
            # =============================================
            ingredients = dish.get("ingredients") or []
            row2_y = y + 60 if not multi_col else y + 50
            if ingredients:
                MAX_ING = 8
                shown = ingredients[:MAX_ING]
                ing_str = "、".join(shown)
                if len(ingredients) > MAX_ING:
                    ing_str += "…"
                ing_line = f"含：{ing_str}"
                # Truncate if too wide for column
                max_ing_chars = wrap_n + 2
                if len(ing_line) > max_ing_chars:
                    ing_line = ing_line[:max_ing_chars - 1] + "…"
                draw.text((text_x, row2_y), ing_line, font=body_font, fill="#555555")

            # =============================================
            # ROW 3: 评价：[web_review] · 推荐 ✓ / 一般 / 跳过 ✗
            # Only render if web_review is non-null
            # =============================================
            web_review = (dish.get("web_review") or "").strip() or None
            web_rec = dish.get("web_recommendation") or None
            row3_y = row2_y + (24 if not multi_col else 20)

            if web_review and not multi_col:
                # Truncate review to fit
                max_review_chars = wrap_n - 4
                review_text = web_review if len(web_review) <= max_review_chars else web_review[:max_review_chars - 1] + "…"
                rec_label = RECOMMENDATION_LABEL.get(web_rec, "")
                rec_color = RECOMMENDATION_COLOR.get(web_rec, "#888888")

                full_line = f"评价：{review_text}"
                draw.text((text_x, row3_y), full_line, font=body_font, fill="#444444")

                if rec_label:
                    # Place recommendation tag at end of review line
                    try:
                        bbox = draw.textbbox((0, 0), full_line, font=body_font)
                        line_w = bbox[2] - bbox[0]
                    except Exception:
                        line_w = len(full_line) * 10
                    rec_x = text_x + line_w + 10
                    # Cap so it doesn't overflow column
                    if rec_x + len(rec_label) * 12 < right_x:
                        draw.text((rec_x, row3_y), f"· {rec_label}", font=body_font, fill=rec_color)
                    else:
                        # Put rec label on next sub-line
                        draw.text((text_x, row3_y + 22), f"  · {rec_label}", font=body_font, fill=rec_color)

            elif web_review and multi_col:
                # In multi-col, just show a truncated review + rec on one line, no 评价: prefix
                max_review_chars = wrap_n - 6
                review_text = web_review if len(web_review) <= max_review_chars else web_review[:max_review_chars - 1] + "…"
                rec_label = RECOMMENDATION_LABEL.get(web_rec, "")
                rec_color = RECOMMENDATION_COLOR.get(web_rec, "#888888")
                combined = review_text + (f" · {rec_label}" if rec_label else "")
                draw.text((text_x, row3_y), combined, font=warn_font, fill="#444444")

            # =============================================
            # ROW 4: personal_warnings (red) — always last
            # In multi-col, skip warnings to avoid overflow
            # =============================================
            warnings = dish.get("personal_warnings") or []
            if warnings and not multi_col:
                row4_y = row3_y + (46 if web_review else 0) + (24 if not multi_col else 20)
                warn_text = " · ".join(warnings[:2])
                draw.text((text_x, row4_y), f"⚠ {warn_text}", font=warn_font, fill="#B85C38")
            elif warnings and multi_col:
                # In multi-col show warnings only if space (row3 skipped when no review)
                if not web_review:
                    draw.text((text_x, row3_y), f"⚠ {warnings[0]}", font=warn_font, fill="#B85C38")

            # Dotted divider
            if di < len(cat_dishes) - 1:
                div_y = y + row_h - 6
                for dx in range(x_start, x_start + col_w, 6):
                    draw.ellipse((dx, div_y, dx + 2, div_y + 2), fill="#999")

            y_cursor += row_h

    return y_cursor


# Compute canvas height
row_h_single = ROW_H_SINGLE
row_h_multi = ROW_H_MULTI

if N_COLS == 1:
    col_heights = [compute_col_height(col_grouped[0], row_h_single)]
else:
    col_heights = [compute_col_height(cg, row_h_multi) for cg in col_grouped]

content_H = max(col_heights) if col_heights else row_h_single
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
    blurb_lines = wrap_text(restaurant_blurb, 38)[:2]
    for li, line in enumerate(blurb_lines):
        draw.text((W // 2, banner_y + 15 + li * 24), line,
                  font=H_BLURB, anchor="mm", fill="#5C5040")

# ----- Draw columns -----
if N_COLS == 1:
    col_w = W - LEFT_MARGIN - RIGHT_MARGIN
    draw_col(canvas, draw, col_grouped[0], LEFT_MARGIN, col_w, TOP, multi_col=False)
else:
    usable_w = W - LEFT_MARGIN - RIGHT_MARGIN - (N_COLS - 1) * COL_GAP
    col_w = usable_w // N_COLS

    for col_idx in range(N_COLS):
        x_start = LEFT_MARGIN + col_idx * (col_w + COL_GAP)

        if col_idx > 0:
            div_x = x_start - COL_GAP // 2
            for dy in range(TOP, TOP + content_H, 10):
                draw.line((div_x, dy, div_x, dy + 5), fill="#cccccc", width=1)

        draw_col(canvas, draw, col_grouped[col_idx], x_start, col_w, TOP, multi_col=True)

out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
n_categories_total = sum(len(cg) for cg in col_grouped)
N_total = sum(len(cd) for cd in col_dishes)
print(f"Saved compiled menu: {out}")
print(f"  Size: {W}x{H}  ·  {N_COLS} columns  ·  {n_categories_total} categories  ·  {N_total} dishes")
