"""Compose menu image — pure text-flow style (no white cards, no borders).

Design language: 米黄背景 + 直接排版 + 虚线菜间分隔
Usage: python3 compose_menu.py <work_dir>
  work_dir contains: recognize.json + dish_{i}_*.png/jpg
  output: <work_dir>/menu_compiled.png
"""
from PIL import Image, ImageDraw, ImageFont
import json, glob, os, sys
from collections import OrderedDict

# ============================================================
# Design Tokens
# ============================================================
COLOR_CANVAS       = "#FFFFFF"   # page background (white)
COLOR_TEXT_PRIMARY = "#2A2218"   # 菜名、主文字
COLOR_TEXT_MID     = "#5C5040"   # 中强度文字
COLOR_TEXT_MUTED   = "#9A8B6A"   # 分类标签、英文副名
COLOR_ACCENT_WARM  = "#B85C38"   # 餐厅 dot、标题强调
COLOR_ACCENT_GREEN = "#8A9E7A"   # 价格 tag 文字、sage
COLOR_SPICY_TEXT   = "#D94F3D"   # 辣度 tag 文字
COLOR_BORDER_SUB   = "#DDD3BC"   # 分区细线 / 虚线

# Tag background colors  (ingredient system)
TAG_MEAT     = ("#F5E6DC", "#8B4513")
TAG_SEAFOOD  = ("#DCE9F0", "#2A6880")
TAG_VEG      = ("#DDF0DC", "#2D7A3A")
TAG_EGG      = ("#FBF3D0", "#7A6020")
TAG_GRAIN    = ("#F5EDE0", "#7A5C30")
TAG_SOUP     = ("#EDE5D8", "#6B5040")
TAG_OTHER    = ("#F0EEFA", "#5B4B8A")
TAG_DEFAULT  = ("#EDE3C8", "#5C5040")   # cooking method / portion
TAG_PRICE    = ("rgba_price",  COLOR_ACCENT_GREEN)
TAG_SPICY    = ("rgba_spicy",  COLOR_SPICY_TEXT)
TAG_CALORIE  = ("#EDE3C8", COLOR_TEXT_MUTED)

INGREDIENT_TAG = {
    "meat":      TAG_MEAT,
    "seafood":   TAG_SEAFOOD,
    "vegetable": TAG_VEG,
    "egg":       TAG_EGG,
    "tofu":      TAG_EGG,
    "noodle":    TAG_GRAIN,
    "rice":      TAG_GRAIN,
    "grain":     TAG_GRAIN,
    "soup":      TAG_SOUP,
    "dessert":   TAG_OTHER,
    "mixed":     TAG_OTHER,
}

INGREDIENT_LABEL = {
    "meat": "肉", "seafood": "海鲜", "vegetable": "蔬菜",
    "egg": "蛋", "tofu": "豆", "noodle": "面", "rice": "米",
    "grain": "谷", "soup": "汤", "dessert": "甜品", "mixed": "综合",
}

COOKING_LABEL = {
    "stir_fried": "炒", "deep_fried": "炸", "grilled": "烤",
    "steamed": "蒸", "braised": "焖", "raw": "生",
    "cold_dressed": "凉拌", "boiled": "煮", "baked": "烘焙",
}

PORTION_LABEL = {
    "small": "小份", "medium": "中份", "large": "大份", "shareable": "多人份",
}

CALORIE_LABEL = {
    "low": "轻卡", "medium": "中卡", "high": "重卡",
}

DIETARY_LABEL = {
    "vegetarian": "V", "vegan": "VG", "gluten_free": "GF",
    "contains_nuts": "N", "contains_alcohol": "A", "halal": "H", "kosher": "K",
}
DIETARY_COLORS = {
    "vegetarian":     ("#2D7A3A", "#2D7A3A"),
    "vegan":          ("#1A5C30", "#1A5C30"),
    "gluten_free":    ("#B86010", "#B86010"),
    "contains_nuts":  ("#7A4520", "#7A4520"),
    "contains_alcohol":("#6B4030","#6B4030"),
    "halal":          ("#5B4B8A", "#5B4B8A"),
    "kosher":         ("#888888", "#888888"),
}

CURRENCY_SYMBOL = {"EUR": "€", "CNY": "¥", "USD": "$", "GBP": "£", "JPY": "¥"}

# ============================================================
# Layout constants — flow mode (no cards)
# ============================================================
IMG_H         = 380       # 4:3 image block height (slightly larger than card mode)
CONTENT_PAD_H = 28        # horizontal indent for text (below image)
TAG_H         = 26        # tag height
TAG_PAD_X     = 11        # tag horizontal padding
TAG_RADIUS    = 5         # tag corner radius
TAG_GAP       = 7         # gap between tags

LINE_CAT      = 14        # category font size
LINE_NAME_LG  = 32        # Songti dish name large
LINE_NAME_SM  = 27        # Songti dish name small (multi-col)
LINE_NAME_EN  = 13        # Times Italic english name
LINE_ZH       = 15        # name_zh Hiragino
LINE_SUMMARY  = 16        # summary_zh Hiragino
LINE_WARN     = 13        # warning line

# Spacing between text elements (tight flow)
GAP_IMG_TEXT  = 16        # image → first text line
GAP_CAT_NAME  = 6         # category label → dish name
GAP_NAME_ZH   = 10        # name → name_zh / name_en (CJK names render taller than font.size)
GAP_ZH_EN     = 2         # name_zh → name_en
GAP_EN_SUM    = 4         # name_en (or zh if no en) → summary
GAP_SUM_TAGS  = 12        # summary → tag row
GAP_TAGS_WARN = 8         # tags → warning
GAP_WARN_DIV  = 24        # warning → dashed divider
GAP_DIV_NEXT  = 24        # dashed divider → next dish image  (no separator after last)

SECTION_GAP   = 36        # gap before category section header

# Single-col canvas
W_SINGLE   = 1280
W_DOUBLE   = 1600
SIDE_PAD   = 60           # canvas left/right margin
TOP_TITLE  = 200          # space for MENU title + rule
BOTTOM_PAD = 80
COL_GAP_W  = 60

# ============================================================
# Font loading
# ============================================================
def _font(path, size, index=0):
    try:
        return ImageFont.truetype(path, size, index=index)
    except Exception:
        return ImageFont.load_default()

# Dish name: Georgia Italic for ASCII (paper-menu look), Songti for CJK (Georgia
# has no CJK glyphs and renders Chinese as tofu boxes).
F_NAME_LG  = _font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", LINE_NAME_LG)
F_NAME_SM  = _font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", LINE_NAME_SM)
F_NAME_LG_CJK = _font("/System/Library/Fonts/Songti.ttc", LINE_NAME_LG, index=1)
F_NAME_SM_CJK = _font("/System/Library/Fonts/Songti.ttc", LINE_NAME_SM, index=1)


def _has_cjk(text):
    """Return True if any character is in the CJK Unified Ideographs ranges."""
    return any(
        '一' <= c <= '鿿'           # CJK Unified Ideographs
        or '぀' <= c <= 'ヿ'         # Hiragana + Katakana
        or '가' <= c <= '힯'         # Hangul
        for c in text
    )

F_HIR_LG   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", LINE_ZH, index=0)
F_HIR_SM   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 13, index=0)
F_HIR_CAT  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", LINE_CAT, index=0)
F_HIR_SUM  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", LINE_SUMMARY, index=0)
F_HIR_SUM_SM = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 14, index=0)

F_EN_LG    = _font("/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf", LINE_NAME_EN + 2)
F_EN_SM    = _font("/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf", LINE_NAME_EN)

F_TITLE    = _font("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
F_SEC_HDR  = _font("/System/Library/Fonts/Supplemental/Georgia.ttf", 20)
F_REST     = _font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 22)

F_TAG_LG   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 13, index=0)
F_TAG_SM   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 12, index=0)

F_WARN_LG  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", LINE_WARN, index=0)
F_WARN_SM  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 12, index=0)

# ============================================================
# Helpers
# ============================================================
def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def text_width(draw, text, font):
    try:
        bb = draw.textbbox((0, 0), text, font=font)
        return bb[2] - bb[0]
    except Exception:
        return len(text) * (font.size if hasattr(font, 'size') else 10)


def draw_tag(draw, x, y, label, style, font, tag_h=TAG_H, tag_pad=TAG_PAD_X, tag_r=TAG_RADIUS):
    """Draw a colored tag pill. Returns x_after."""
    bg_key, fg_hex = style
    tw = text_width(draw, label, font)
    box_w = tw + tag_pad * 2
    x1, y1 = x + box_w, y + tag_h

    if bg_key == "rgba_price":
        fill = (242, 235, 212)
    elif bg_key == "rgba_spicy":
        fill = (248, 230, 228)
    else:
        fill = hex_to_rgb(bg_key)

    draw.rounded_rectangle([x, y, x1, y1], radius=tag_r, fill=fill)

    fg = hex_to_rgb(fg_hex)
    ty = y + (tag_h - font.size) // 2
    draw.text((x + tag_pad, ty), label, font=font, fill=fg)

    return x + box_w + TAG_GAP


def wrap_cjk(draw, text, font, max_w):
    """Wrap mixed CJK/ASCII text to fit max_w pixels. Returns list of lines."""
    if not text:
        return []
    words = []
    cur = ""
    for ch in text:
        if ord(ch) > 0x4E00:
            if cur:
                words.append(cur); cur = ""
            words.append(ch)
        else:
            cur += ch
    if cur:
        words.append(cur)

    lines = []
    line = ""
    for w in words:
        test = line + w
        if text_width(draw, test, font) <= max_w:
            line = test
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines if lines else [text]


def draw_dashed_line(draw, x0, x1, y, color, dash=8, gap=6, width=1):
    """Draw a horizontal dashed line from x0 to x1."""
    cx = x0
    while cx < x1:
        draw.line((cx, y, min(cx + dash, x1), y), fill=color, width=width)
        cx += dash + gap


# ============================================================
# Dish height estimation (for canvas pre-allocation)
# ============================================================
def estimate_dish_h(dish, col_w, multi_col):
    """Estimate full dish block height (image + text + divider gap)."""
    img_h_actual = int(col_w * 3 / 4)
    img_h_actual = min(img_h_actual, IMG_H)

    dummy_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    name_f  = F_NAME_SM if multi_col else F_NAME_LG
    hir_f   = F_HIR_SM  if multi_col else F_HIR_LG
    sum_f   = F_HIR_SUM_SM if multi_col else F_HIR_SUM
    en_f    = F_EN_SM   if multi_col else F_EN_LG

    text_w  = col_w - CONTENT_PAD_H * 2
    h = img_h_actual + GAP_IMG_TEXT

    cat = (dish.get("category") or "").strip()
    if cat:
        h += LINE_CAT + GAP_CAT_NAME

    name_lines = wrap_cjk(dummy_draw, dish.get("name", ""), name_f, text_w)
    h += len(name_lines) * (name_f.size + 4) + GAP_NAME_ZH

    name_zh = (dish.get("name_zh") or "").strip()
    if name_zh:
        h += hir_f.size + GAP_ZH_EN

    name_en = (dish.get("name_en") or "").strip()
    name_str = dish.get("name", "")
    if name_en and name_en.lower() != name_str.lower():
        h += en_f.size + GAP_EN_SUM

    summary_zh = (dish.get("summary_zh") or "").strip()
    if summary_zh:
        h += sum_f.size + GAP_SUM_TAGS
    else:
        h += GAP_SUM_TAGS  # still need gap before tags

    h += TAG_H + GAP_TAGS_WARN

    warnings = dish.get("personal_warnings") or []
    if warnings:
        warn_f = F_WARN_SM if multi_col else F_WARN_LG
        h += warn_f.size + 8 + GAP_WARN_DIV
    else:
        h += GAP_WARN_DIV

    # dashed divider line itself (1px) + gap to next
    h += 1 + GAP_DIV_NEXT

    return h


# ============================================================
# Single dish renderer (flow — no card background)
# ============================================================
def draw_dish(canvas, draw, dish, dish_idx, x, y, col_w, multi_col, tmpdir, is_last):
    """Draw one dish in flow style. Returns height consumed."""
    name_f  = F_NAME_SM  if multi_col else F_NAME_LG
    en_f    = F_EN_SM    if multi_col else F_EN_LG
    hir_f   = F_HIR_SM   if multi_col else F_HIR_LG
    sum_f   = F_HIR_SUM_SM if multi_col else F_HIR_SUM
    tag_f   = F_TAG_SM   if multi_col else F_TAG_LG
    warn_f  = F_WARN_SM  if multi_col else F_WARN_LG

    text_w = col_w - CONTENT_PAD_H * 2
    text_x = x + CONTENT_PAD_H

    img_h = int(col_w * 3 / 4)
    img_h = min(img_h, IMG_H)

    cur_y = y

    # ---- Image: paste directly onto 米黄 canvas (no white card wrapper) ----
    # Image region background matches canvas so aspectFit padding is invisible
    fallback_bg = hex_to_rgb(COLOR_CANVAS)
    img_region = Image.new("RGB", (col_w, img_h), fallback_bg)

    img_path = None
    for ext in ("png", "jpg", "jpeg"):
        candidates = glob.glob(f"{tmpdir}/dish_{dish_idx}_*.{ext}")
        if candidates:
            img_path = candidates[0]
            break

    if img_path:
        try:
            dimg = Image.open(img_path).convert("RGB")
            src_w, src_h = dimg.size
            # aspectFit: scale image to fit within (col_w, img_h) without cropping.
            # Centered with canvas-color padding on the shorter axis.
            scale = min(col_w / src_w, img_h / src_h)
            new_w = int(src_w * scale)
            new_h = int(src_h * scale)
            dimg = dimg.resize((new_w, new_h), Image.LANCZOS)
            paste_x = (col_w - new_w) // 2
            paste_y = (img_h - new_h) // 2
            img_region.paste(dimg, (paste_x, paste_y))
        except Exception as e:
            print(f"  ! image load error dish {dish_idx}: {e}")
            d2 = ImageDraw.Draw(img_region)
            d2.text((col_w // 2, img_h // 2), "暂无图",
                    font=hir_f, anchor="mm", fill=hex_to_rgb(COLOR_TEXT_MUTED))

    canvas.paste(img_region, (x, cur_y))
    cur_y += img_h + GAP_IMG_TEXT

    # ---- Category label (uppercase muted small) ----
    dummy_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    cat = (dish.get("category") or "").strip()
    if cat:
        draw.text((text_x, cur_y), cat.upper(), font=F_HIR_CAT,
                  fill=hex_to_rgb(COLOR_TEXT_MUTED))
        cur_y += LINE_CAT + GAP_CAT_NAME

    # ---- Dish name (Georgia Italic) with serving_temperature dot prefix ----
    TEMP_DOT_COLORS = {
        "hot":              "#D94F3D",   # red
        "cold":             "#3A78B0",   # blue
        "room_temperature": "#9A8B6A",   # grey-tan
    }
    TEMP_DOT_D = 6    # dot diameter px
    name_str = dish.get("name", "")
    # Swap font if dish name contains CJK characters — Georgia has no CJK glyphs
    if _has_cjk(name_str):
        name_f = F_NAME_SM_CJK if multi_col else F_NAME_LG_CJK
    name_lines = wrap_cjk(draw, name_str, name_f, text_w)
    temp_key = (dish.get("serving_temperature") or "").strip()
    dot_color = TEMP_DOT_COLORS.get(temp_key)

    for line_idx, ln in enumerate(name_lines):
        line_x = text_x
        line_y = cur_y
        # Draw temperature dot only on the first name line, vertically centered
        if line_idx == 0 and dot_color:
            dot_x = line_x
            dot_y = line_y + (name_f.size - TEMP_DOT_D) // 2
            draw.ellipse((dot_x, dot_y, dot_x + TEMP_DOT_D, dot_y + TEMP_DOT_D),
                         fill=hex_to_rgb(dot_color))
            line_x += TEMP_DOT_D + 5   # indent text past the dot
        draw.text((line_x, line_y), ln, font=name_f,
                  fill=hex_to_rgb(COLOR_TEXT_PRIMARY))
        cur_y += name_f.size + 4
    cur_y += GAP_NAME_ZH - 4  # offset the extra 4 already added

    # ---- name_zh (Hiragino muted) — skip if identical to name (avoids overlap on Chinese menus) ----
    name_zh = (dish.get("name_zh") or "").strip()
    if name_zh and name_zh != name_str:
        draw.text((text_x, cur_y), name_zh, font=hir_f,
                  fill=hex_to_rgb(COLOR_TEXT_MUTED))
        cur_y += hir_f.size + GAP_ZH_EN

    # ---- name_en (Times Italic muted, only if different from name) ----
    name_en = (dish.get("name_en") or "").strip()
    if name_en and name_en.lower() != name_str.lower():
        draw.text((text_x, cur_y), name_en, font=en_f,
                  fill=hex_to_rgb(COLOR_TEXT_MUTED))
        cur_y += en_f.size + GAP_EN_SUM
    else:
        cur_y += 2  # minimal gap when no en name

    # ---- summary_zh (sentence, mid-gray) ----
    summary_zh = (dish.get("summary_zh") or "").strip()
    if summary_zh:
        # Allow wrap for summary
        sum_lines = wrap_cjk(draw, summary_zh, sum_f, text_w)
        for sln in sum_lines:
            draw.text((text_x, cur_y), sln, font=sum_f,
                      fill=hex_to_rgb(COLOR_TEXT_MID))
            cur_y += sum_f.size + 3
        cur_y += GAP_SUM_TAGS - 3

    else:
        cur_y += GAP_SUM_TAGS

    # ---- Tag row ----
    tx = text_x
    d = dish

    # ingredient tag
    main_ing = d.get("main_ingredient") or ""
    if main_ing in INGREDIENT_TAG:
        label = INGREDIENT_LABEL.get(main_ing, main_ing)
        tx = draw_tag(draw, tx, cur_y, label, INGREDIENT_TAG[main_ing], tag_f)

    # cooking_method: NOT rendered (降为内部字段 per PRD)
    # portion_size:   NOT rendered (deleted per PRD)
    # calorie_level:  NOT rendered (deleted per PRD)

    # spicy / flavor
    spicy = d.get("spicy_level") or 0
    if spicy and spicy >= 1:
        dots = "●" * min(int(spicy), 3)
        flavor = d.get("flavor") or ""
        spicy_label = dots + (" " + flavor if flavor else "")
        tx = draw_tag(draw, tx, cur_y, spicy_label, TAG_SPICY, tag_f)
    elif d.get("flavor"):
        tx = draw_tag(draw, tx, cur_y, d["flavor"], TAG_DEFAULT, tag_f)

    # price
    price = d.get("price")
    currency = d.get("currency", "")
    if price is not None:
        sym = CURRENCY_SYMBOL.get(currency, currency or "")
        if isinstance(price, float) and price != int(price):
            ps = f"{int(price)}.{round((price - int(price))*100):02d}"
        else:
            ps = str(int(price))
        price_label = f"{sym}{ps}" if sym else ps
        tx = draw_tag(draw, tx, cur_y, price_label, TAG_PRICE, tag_f)

    # dietary circles — solid filled, white text (菜名行右侧)
    dietary = d.get("dietary_tags") or []
    F_DIETARY = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 11, 0)
    DIET_CIRCLE_D = 22   # diameter
    for dtag in dietary[:4]:
        dl = DIETARY_LABEL.get(dtag)
        if dl:
            dc_bg, _ = DIETARY_COLORS.get(dtag, ("#888888", "#888888"))
            draw.ellipse((tx, cur_y, tx + DIET_CIRCLE_D, cur_y + DIET_CIRCLE_D),
                         fill=hex_to_rgb(dc_bg))
            draw.text((tx + DIET_CIRCLE_D // 2, cur_y + DIET_CIRCLE_D // 2), dl,
                      font=F_DIETARY, anchor="mm", fill=(255, 255, 255))
            tx += DIET_CIRCLE_D + TAG_GAP

    cur_y += TAG_H + GAP_TAGS_WARN

    # ---- Personal warnings ----
    warnings = d.get("personal_warnings") or []
    if warnings:
        warn_str = " · ".join(warnings[:2])
        warn_display = "⚠ " + warn_str
        strip_w = text_w
        strip_h = warn_f.size + 8
        # Left accent bar
        draw.rectangle((text_x, cur_y, text_x + 3, cur_y + strip_h),
                        fill=hex_to_rgb(COLOR_SPICY_TEXT))
        # Warning text
        while text_width(draw, warn_display, warn_f) > strip_w - 12 and len(warn_display) > 4:
            warn_display = warn_display[:-2] + "…"
        draw.text((text_x + 10, cur_y + 4), warn_display, font=warn_f,
                  fill=hex_to_rgb("#A04030"))
        cur_y += strip_h + GAP_WARN_DIV
    else:
        cur_y += GAP_WARN_DIV

    # ---- Dashed divider (skip after last dish in column) ----
    if not is_last:
        draw_dashed_line(draw, x, x + col_w, cur_y,
                         color=hex_to_rgb(COLOR_BORDER_SUB), dash=8, gap=5, width=1)
        cur_y += 1 + GAP_DIV_NEXT

    return cur_y - y


# ============================================================
# Section header
# ============================================================
def draw_section_header(draw, cat_name, x, y, col_w):
    """Draw a category divider. Returns height consumed."""
    cx = x + col_w // 2
    draw.line((x + 30, y + 10, x + col_w - 30, y + 10),
              fill=hex_to_rgb(COLOR_BORDER_SUB), width=1)
    draw.text((cx, y + 28), cat_name.upper(), font=F_SEC_HDR,
              anchor="mm", fill=hex_to_rgb(COLOR_TEXT_MUTED))
    rule_half = min(60, col_w // 4)
    draw.line((cx - rule_half, y + 46, cx + rule_half, y + 46),
              fill=hex_to_rgb(COLOR_TEXT_MUTED), width=1)
    return 58


# ============================================================
# Main
# ============================================================
TMPDIR = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MV_WORK_DIR", ".")
recognized = json.load(open(f"{TMPDIR}/recognize.json"))
dishes = recognized.get("dishes") or []
N = len(dishes)

max_page = max((d.get("page_index") or 1) for d in dishes) if dishes else 1
N_COLS = max(1, min(max_page, 4))
W = W_SINGLE if max_page == 1 else W_DOUBLE

def group_by_category(dish_list):
    grouped = OrderedDict()
    for d in dish_list:
        cat = (d.get("category") or "").strip() or "OTHER"
        grouped.setdefault(cat, []).append(d)
    return grouped

if N_COLS == 1:
    col_dishes = [dishes]
else:
    col_dishes = []
    for col in range(1, N_COLS + 1):
        col_dishes.append([d for d in dishes if (d.get("page_index") or 1) == col])

col_grouped = [group_by_category(cd) for cd in col_dishes]

SIDE_MARGIN = SIDE_PAD
usable_w = W - SIDE_MARGIN * 2 - COL_GAP_W * (N_COLS - 1)
col_w = usable_w // N_COLS
multi_col = N_COLS > 1

# Restaurant banner
restaurant = recognized.get("restaurant") or {}
rest_name  = (restaurant.get("name") or "").strip()
rest_loc   = (restaurant.get("location_hint") or "").strip()
rest_conf  = restaurant.get("confidence") or 0
HAS_BANNER = bool(rest_name and rest_conf >= 70)
BANNER_H   = 60 if HAS_BANNER else 0
TOP = TOP_TITLE + BANNER_H

# Pre-pass: compute per-column heights
def compute_col_layout(grouped_col):
    layout = []
    for cat, cat_dishes in grouped_col.items():
        col_items = []
        for dish in cat_dishes:
            h = estimate_dish_h(dish, col_w, multi_col)
            col_items.append((dish, h))
        layout.append((cat, col_items))
    return layout

col_layouts = [compute_col_layout(cg) for cg in col_grouped]

def total_col_height(layout):
    h = 0
    for i, (cat, items) in enumerate(layout):
        if i > 0:
            h += SECTION_GAP
        h += 58  # section header
        for dish, dh in items:
            h += dh
    return h

col_heights = [total_col_height(cl) for cl in col_layouts]
content_H = max(col_heights) if col_heights else 400
canvas_H = TOP + content_H + BOTTOM_PAD

# ---- Create canvas ----
canvas = Image.new("RGB", (W, canvas_H), hex_to_rgb(COLOR_CANVAS))
draw = ImageDraw.Draw(canvas)

# ---- MENU title ----
draw.text((W // 2, 80), "M E N U", font=F_TITLE, anchor="mm",
          fill=hex_to_rgb(COLOR_TEXT_PRIMARY))
draw.line((SIDE_MARGIN, 130, W - SIDE_MARGIN, 130),
          fill=hex_to_rgb(COLOR_BORDER_SUB), width=1)

# ---- Restaurant banner ----
if HAS_BANNER:
    rest_parts = [rest_name]
    if rest_loc:
        rest_parts.append(rest_loc)
    tier_map = {"fine_dining": "高档", "casual": "休闲", "street_food": "街头",
                "home_cooking": "家常", "chain": "连锁"}
    tier_label = tier_map.get(restaurant.get("tier", ""), "")
    if tier_label:
        rest_parts.append(tier_label)
    rest_line = "  ·  ".join(rest_parts)
    draw.ellipse((SIDE_MARGIN, 150, SIDE_MARGIN + 8, 158),
                 fill=hex_to_rgb(COLOR_ACCENT_WARM))
    draw.text((SIDE_MARGIN + 18, 154 - F_REST.size // 2),
              rest_line, font=F_REST, fill=hex_to_rgb(COLOR_TEXT_MID))

# ---- Draw each column ----
for col_idx, layout in enumerate(col_layouts):
    x_col = SIDE_MARGIN + col_idx * (col_w + COL_GAP_W)
    y_cursor = TOP

    # Vertical dashed separator between columns
    if col_idx > 0:
        sep_x = x_col - COL_GAP_W // 2
        for sy in range(TOP, TOP + content_H, 14):
            draw.line((sep_x, sy, sep_x, sy + 7),
                      fill=hex_to_rgb(COLOR_BORDER_SUB), width=1)

    for sec_idx, (cat, items) in enumerate(layout):
        if sec_idx > 0:
            y_cursor += SECTION_GAP

        sec_h = draw_section_header(draw, cat, x_col, y_cursor, col_w)
        y_cursor += sec_h

        for dish_in_sec_idx, (dish, _) in enumerate(items):
            dish_idx = dishes.index(dish)
            is_last = (dish_in_sec_idx == len(items) - 1 and
                       sec_idx == len(layout) - 1)
            dh = draw_dish(canvas, draw, dish, dish_idx,
                           x_col, y_cursor, col_w, multi_col, TMPDIR, is_last)
            y_cursor += dh

# ---- Save ----
out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
n_cats = sum(len(cl) for cl in col_layouts)
print(f"Saved: {out}")
print(f"  Canvas: {W}x{canvas_H}  |  {N_COLS} col(s)  |  {n_cats} categories  |  {N} dishes")
