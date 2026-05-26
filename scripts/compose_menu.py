"""Compose menu image — editorial card style matching miniprogram wxss.

Design language: warm米黄背景 + 白卡 + 大图(4:3) + Songti菜名 + 彩色tag系统
Usage: python3 compose_menu.py <work_dir>
  work_dir contains: recognize.json + dish_{i}_*.png/jpg
  output: <work_dir>/menu_compiled.png
"""
from PIL import Image, ImageDraw, ImageFont
import json, glob, os, sys
from collections import OrderedDict

# ============================================================
# Design Tokens (translated from wxss)
# rpx → px: 44rpx ≈ 32px (750rpx canvas = 375pt iPhone, 1pt≈2px, then ~0.73 scale for PIL)
# ============================================================
COLOR_CANVAS       = "#F5EDD8"   # page background
COLOR_CARD         = "#FFFFFF"   # card fill
COLOR_CARD_BORDER  = "#DDD3BC"   # 1px card border
COLOR_TEXT_PRIMARY = "#2A2218"   # 菜名、主文字
COLOR_TEXT_MID     = "#5C5040"   # 中强度文字
COLOR_TEXT_MUTED   = "#9A8B6A"   # 分类标签、英文副名
COLOR_ACCENT_WARM  = "#B85C38"   # 餐厅 dot、标题强调
COLOR_ACCENT_GREEN = "#8A9E7A"   # 价格 tag 文字、sage
COLOR_SPICY_TEXT   = "#D94F3D"   # 辣度 tag 文字
COLOR_BORDER_SUB   = "#DDD3BC"   # 分区细线

# Tag background colors  (ingredient system)
TAG_MEAT     = ("#F5E6DC", "#8B4513")
TAG_SEAFOOD  = ("#DCE9F0", "#2A6880")
TAG_VEG      = ("#DDF0DC", "#2D7A3A")
TAG_EGG      = ("#FBF3D0", "#7A6020")
TAG_GRAIN    = ("#F5EDE0", "#7A5C30")
TAG_SOUP     = ("#EDE5D8", "#6B5040")
TAG_OTHER    = ("#F0EEFA", "#5B4B8A")
TAG_DEFAULT  = ("#EDE3C8", "#5C5040")   # cooking method / portion
TAG_PRICE    = ("rgba_price",  COLOR_ACCENT_GREEN)   # special — see draw_tag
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
# Layout constants
# ============================================================
CARD_RADIUS   = 18        # 24rpx ≈ 18px
IMG_H         = 360       # 4:3 image block height (task spec)
CARD_PAD_H    = 22        # horizontal padding inside card info area (28rpx)
CARD_PAD_V_T  = 22        # top padding of text area
CARD_PAD_V_B  = 24        # bottom padding of text area
TAG_H         = 26        # tag height (36rpx ≈ 26px)
TAG_PAD_X     = 11        # tag horizontal padding (14rpx)
TAG_RADIUS    = 5         # tag corner radius (6rpx)
TAG_GAP       = 7         # gap between tags (8rpx)
LINE_CAT      = 14        # category font size
LINE_NAME     = 32        # Songti dish name (44rpx)
LINE_NAME_EN  = 15        # Times Italic english name (22rpx)
LINE_ZH       = 14        # name_zh below english (Hiragino 18px, compact)
LINE_ING      = 14        # ingredients line (Hiragino)
LINE_WARN     = 13        # warning line
CARD_GAP      = 18        # gap between cards (24rpx)
SECTION_GAP   = 36        # gap before category header

# Single-col canvas
W_SINGLE   = 1280
W_DOUBLE   = 1600
SIDE_PAD   = 60           # canvas left/right margin
TOP_TITLE  = 200          # space for MENU title + rule
BOTTOM_PAD = 80

# ============================================================
# Font loading
# ============================================================
def _font(path, size, index=0):
    try:
        return ImageFont.truetype(path, size, index=index)
    except Exception:
        return ImageFont.load_default()

# Songti SC Bold (index 1 = bold weight in .ttc)
F_NAME_LG  = _font("/System/Library/Fonts/Songti.ttc",  32, index=1)
F_NAME_SM  = _font("/System/Library/Fonts/Songti.ttc",  27, index=1)

# Hiragino Sans GB (index 0)
F_HIR_LG   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 15, index=0)
F_HIR_SM   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 13, index=0)
F_HIR_CAT  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 13, index=0)

# Times New Roman Italic (english name)
F_EN_LG    = _font("/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf", 15)
F_EN_SM    = _font("/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf", 13)

# Georgia for MENU title + section headers
F_TITLE    = _font("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
F_SEC_HDR  = _font("/System/Library/Fonts/Supplemental/Georgia.ttf", 20)
F_REST     = _font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 22)

# Tag text
F_TAG_LG   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 13, index=0)
F_TAG_SM   = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 12, index=0)

# Warning
F_WARN_LG  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 13, index=0)
F_WARN_SM  = _font("/System/Library/Fonts/Hiragino Sans GB.ttc", 12, index=0)

# ============================================================
# Helpers
# ============================================================
def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def draw_rounded_rect(draw, xy, radius, fill, outline=None, outline_width=1):
    x0, y0, x1, y1 = xy
    r = min(radius, (x1-x0)//2, (y1-y0)//2)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill,
                            outline=outline, width=outline_width)


def text_width(draw, text, font):
    try:
        bb = draw.textbbox((0, 0), text, font=font)
        return bb[2] - bb[0]
    except Exception:
        return len(text) * (font.size if hasattr(font, 'size') else 10)


def draw_tag(draw, x, y, label, style, font, tag_h=TAG_H, tag_pad=TAG_PAD_X, tag_r=TAG_RADIUS):
    """Draw a colored tag pill. Returns (x_after, tag_width)."""
    bg_key, fg_hex = style
    tw = text_width(draw, label, font)
    box_w = tw + tag_pad * 2
    x1, y1 = x + box_w, y + tag_h

    # Background fill
    if bg_key == "rgba_price":
        bg = (200, 140, 32, 30)   # rgba(200,140,32,0.12) → ~30 alpha
        # PIL rounded_rect doesn't support RGBA fill on RGB canvas directly
        # Use a slightly transparent approximation
        fill = (242, 235, 212)    # light warm yellow
    elif bg_key == "rgba_spicy":
        fill = (248, 230, 228)    # rgba(217,79,61,0.10) approx
    else:
        fill = hex_to_rgb(bg_key)

    draw_rounded_rect(draw, (x, y, x1, y1), tag_r, fill=fill)

    # Text
    fg = hex_to_rgb(fg_hex)
    ty = y + (tag_h - font.size) // 2
    draw.text((x + tag_pad, ty), label, font=font, fill=fg)

    return x + box_w + TAG_GAP, box_w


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


# ============================================================
# Card height computation (for canvas pre-allocation)
# ============================================================
def card_content_lines(dish):
    """Count extra lines below the main name block for height estimation."""
    has_summary = bool((dish.get("summary_zh") or "").strip())
    has_warn    = bool(dish.get("personal_warnings"))
    # tags row: always 1 line
    return 1 + int(has_summary) + int(has_warn)


def estimate_card_h(dish, card_w, multi_col):
    """Estimate full card height including image and text block."""
    # Image: fixed 4:3 using card_w
    img_h_actual = int(card_w * 3 / 4)
    img_h_actual = min(img_h_actual, 380)

    # Text area
    pad_h = CARD_PAD_H
    pad_v = CARD_PAD_V_T + CARD_PAD_V_B

    # category label
    h = 0
    if dish.get("category"):
        h += LINE_CAT + 6

    # name (Songti, may wrap in narrow double-col)
    name_f = F_NAME_SM if multi_col else F_NAME_LG
    dummy_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    name_lines = wrap_cjk(dummy_draw, dish.get("name", ""), name_f, card_w - pad_h * 2)
    h += len(name_lines) * (name_f.size + 4) + 6

    # name_zh
    if dish.get("name_zh"):
        h += LINE_ZH + 4

    # english name
    if dish.get("name_en") and dish.get("name_en") != dish.get("name"):
        h += LINE_NAME_EN + 4

    # summary_zh
    if (dish.get("summary_zh") or "").strip():
        h += LINE_ING + 4

    # tags row
    h += TAG_H + 10

    # warning
    if dish.get("personal_warnings"):
        h += LINE_WARN + 6 + 4

    h += pad_v

    return img_h_actual + h


# ============================================================
# Single card renderer
# ============================================================
def draw_card(canvas, draw, dish, dish_idx, x, y, card_w, multi_col, tmpdir):
    """Draw one dish card. Returns (card height drawn)."""
    name_f   = F_NAME_SM  if multi_col else F_NAME_LG
    en_f     = F_EN_SM    if multi_col else F_EN_LG
    hir_f    = F_HIR_SM   if multi_col else F_HIR_LG
    tag_f    = F_TAG_SM   if multi_col else F_TAG_LG
    warn_f   = F_WARN_SM  if multi_col else F_WARN_LG

    pad_h = CARD_PAD_H

    # ----- Image block: fixed 4:3 aspect, fills card width -----
    img_h = int(card_w * 3 / 4)
    img_h = min(img_h, 380)

    # Card background (full extent — pre-compute total height)
    # We draw card bg at the end once we know height; for now draw image + text progressively.

    # Image area background (fallback米色)
    fallback_bg = hex_to_rgb("#EDE3C8")
    img_region = Image.new("RGB", (card_w, img_h), fallback_bg)

    img_path = None
    for ext in ("png", "jpg", "jpeg"):
        candidates = glob.glob(f"{tmpdir}/dish_{dish_idx}_*.{ext}")
        if candidates:
            img_path = candidates[0]
            break

    if img_path:
        try:
            dimg = Image.open(img_path).convert("RGB")
            # aspectFill: crop to fill card_w × img_h
            src_w, src_h = dimg.size
            scale = max(card_w / src_w, img_h / src_h)
            new_w = int(src_w * scale)
            new_h = int(src_h * scale)
            dimg = dimg.resize((new_w, new_h), Image.LANCZOS)
            # Center crop
            cx = (new_w - card_w) // 2
            cy = (new_h - img_h) // 2
            dimg = dimg.crop((cx, cy, cx + card_w, cy + img_h))
            img_region.paste(dimg, (0, 0))
        except Exception as e:
            print(f"  ! image load error dish {dish_idx}: {e}")
            # Draw placeholder text
            d2 = ImageDraw.Draw(img_region)
            d2.text((card_w // 2, img_h // 2), "暂无图",
                    font=hir_f, anchor="mm", fill=hex_to_rgb(COLOR_TEXT_MUTED))

    # ---- Text area ----
    dummy_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    text_x = pad_h
    text_right = card_w - pad_h
    text_w = text_right - text_x

    cur_y = CARD_PAD_V_T

    # category label (uppercase muted)
    cat = dish.get("category", "")
    if cat:
        draw_cat = dummy_draw   # use dummy to measure; we'll actually draw on real canvas below
        cat_upper = cat.upper()
        # We collect all text renders into a list then apply to canvas

    # We build text elements list and compute total height
    elements = []

    if cat:
        elements.append(("cat", cat.upper()))

    # main name + dietary icons
    name_str = dish.get("name", "")
    elements.append(("name", name_str))

    # name_zh (chinese translation)
    name_zh = (dish.get("name_zh") or "").strip()
    if name_zh:
        elements.append(("zh", name_zh))

    # english name (name_en, italic, if different from name)
    name_en = (dish.get("name_en") or "").strip()
    if name_en and name_en.lower() != name_str.lower():
        elements.append(("en", name_en))

    # summary_zh (sentence description, replaces "含：..." ingredient list)
    summary_zh = (dish.get("summary_zh") or "").strip()
    if summary_zh:
        elements.append(("summary", summary_zh))

    # tags row
    elements.append(("tags", dish))

    # personal_warnings
    warnings = dish.get("personal_warnings") or []
    if warnings:
        warn_str = " · ".join(warnings[:2])
        elements.append(("warn", warn_str))

    # ---- Measure total text block height ----
    def measure_element(el_type, el_data):
        if el_type == "cat":
            return LINE_CAT + 6
        elif el_type == "name":
            lines = wrap_cjk(dummy_draw, el_data, name_f, text_w)
            return len(lines) * (name_f.size + 4) + 4
        elif el_type == "zh":
            return hir_f.size + 4
        elif el_type == "en":
            return en_f.size + 4
        elif el_type == "summary":
            return hir_f.size + 4
        elif el_type == "tags":
            return TAG_H + 12
        elif el_type == "warn":
            return warn_f.size + 6 + 4   # 6px for warning strip padding
        return 0

    total_text_h = CARD_PAD_V_T
    for et, ed in elements:
        total_text_h += measure_element(et, ed)
    total_text_h += CARD_PAD_V_B

    card_h = img_h + total_text_h

    # ---- Now draw card background onto canvas ----
    # Card background with rounded corners
    draw_rounded_rect(draw,
                      (x, y, x + card_w, y + card_h),
                      CARD_RADIUS,
                      fill=hex_to_rgb(COLOR_CARD),
                      outline=hex_to_rgb(COLOR_CARD_BORDER),
                      outline_width=1)

    # Paste image into card (with rounded top corners via mask)
    # Simple approach: paste image then overdraw rounded rect outline on top
    canvas.paste(img_region, (x, y))

    # Redraw card border on top of image (PIL paste overwrites border)
    # Re-draw just the border line
    draw_rounded_rect(draw,
                      (x, y, x + card_w, y + card_h),
                      CARD_RADIUS,
                      fill=None,
                      outline=hex_to_rgb(COLOR_CARD_BORDER),
                      outline_width=1)

    # White text background area (below image)
    draw.rectangle((x, y + img_h, x + card_w, y + card_h),
                   fill=hex_to_rgb(COLOR_CARD))
    # Re-apply bottom border arc
    draw_rounded_rect(draw,
                      (x, y, x + card_w, y + card_h),
                      CARD_RADIUS,
                      fill=None,
                      outline=hex_to_rgb(COLOR_CARD_BORDER),
                      outline_width=1)

    # ---- Draw text elements ----
    abs_x = x + text_x
    abs_y = y + img_h + CARD_PAD_V_T

    for et, ed in elements:
        if et == "cat":
            draw.text((abs_x, abs_y), ed, font=F_HIR_CAT,
                      fill=hex_to_rgb(COLOR_TEXT_MUTED))
            abs_y += LINE_CAT + 6

        elif et == "name":
            lines = wrap_cjk(draw, ed, name_f, text_w)
            for ln in lines:
                draw.text((abs_x, abs_y), ln, font=name_f,
                          fill=hex_to_rgb(COLOR_TEXT_PRIMARY))
                abs_y += name_f.size + 4
            abs_y += 2   # small extra gap after name

        elif et == "zh":
            draw.text((abs_x, abs_y), ed, font=hir_f,
                      fill=hex_to_rgb(COLOR_TEXT_MUTED))
            abs_y += hir_f.size + 4

        elif et == "en":
            draw.text((abs_x, abs_y), ed, font=en_f,
                      fill=hex_to_rgb(COLOR_TEXT_MUTED))
            abs_y += en_f.size + 4

        elif et == "summary":
            # Sentence description (summary_zh) — truncate if too wide
            display = ed
            while text_width(draw, display, hir_f) > text_w and len(display) > 4:
                display = display[:-2] + "…"
            draw.text((abs_x, abs_y), display, font=hir_f,
                      fill=hex_to_rgb(COLOR_TEXT_MID))
            abs_y += hir_f.size + 4

        elif et == "tags":
            d = ed
            tx = abs_x
            # ---- ingredient tag ----
            main_ing = d.get("main_ingredient") or ""
            if main_ing in INGREDIENT_TAG:
                label = INGREDIENT_LABEL.get(main_ing, main_ing)
                tx, _ = draw_tag(draw, tx, abs_y, label,
                                  INGREDIENT_TAG[main_ing], tag_f,
                                  TAG_H, TAG_PAD_X, TAG_RADIUS)

            # ---- cooking method tag ----
            cook = d.get("cooking_method") or ""
            cook_label = COOKING_LABEL.get(cook)
            if cook_label:
                tx, _ = draw_tag(draw, tx, abs_y, cook_label,
                                  TAG_DEFAULT, tag_f, TAG_H, TAG_PAD_X, TAG_RADIUS)

            # ---- portion size tag ----
            portion = d.get("portion_size") or ""
            portion_label = PORTION_LABEL.get(portion)
            if portion_label:
                tx, _ = draw_tag(draw, tx, abs_y, portion_label,
                                  TAG_DEFAULT, tag_f, TAG_H, TAG_PAD_X, TAG_RADIUS)

            # ---- spicy/flavor tag ----
            spicy = d.get("spicy_level") or 0
            if spicy and spicy >= 1:
                dots = "●" * min(int(spicy), 3)
                flavor = d.get("flavor") or ""
                spicy_label = dots + (" " + flavor if flavor else "")
                tx, _ = draw_tag(draw, tx, abs_y, spicy_label,
                                  TAG_SPICY, tag_f, TAG_H, TAG_PAD_X, TAG_RADIUS)
            elif d.get("flavor"):
                tx, _ = draw_tag(draw, tx, abs_y, d["flavor"],
                                  TAG_DEFAULT, tag_f, TAG_H, TAG_PAD_X, TAG_RADIUS)

            # ---- calorie tag ----
            cal = d.get("calorie_level") or ""
            cal_label = CALORIE_LABEL.get(cal)
            if cal_label:
                tx, _ = draw_tag(draw, tx, abs_y, cal_label,
                                  TAG_CALORIE, tag_f, TAG_H, TAG_PAD_X, TAG_RADIUS)

            # ---- price tag ----
            price = d.get("price")
            currency = d.get("currency", "")
            if price is not None:
                sym = CURRENCY_SYMBOL.get(currency, currency or "")
                if isinstance(price, float) and price != int(price):
                    ps = f"{int(price)}.{round((price - int(price))*100):02d}"
                else:
                    ps = str(int(price))
                price_label = f"{sym}{ps}" if sym else ps
                tx, _ = draw_tag(draw, tx, abs_y, price_label,
                                  TAG_PRICE, tag_f, TAG_H, TAG_PAD_X, TAG_RADIUS)

            # ---- dietary tags (small circles, after price) ----
            dietary = d.get("dietary_tags") or []
            for dtag in dietary[:2]:
                dl = DIETARY_LABEL.get(dtag)
                if dl:
                    dc = DIETARY_COLORS.get(dtag, ("#888", "#888"))
                    circle_r = TAG_H // 2
                    cx2, cy2 = tx + circle_r, abs_y + circle_r
                    draw.ellipse((tx, abs_y, tx + TAG_H, abs_y + TAG_H),
                                 outline=hex_to_rgb(dc[0]), width=1,
                                 fill=hex_to_rgb(COLOR_CARD))
                    draw.text((cx2, cy2), dl, font=_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 11, 0),
                              anchor="mm", fill=hex_to_rgb(dc[1]))
                    tx += TAG_H + TAG_GAP

            abs_y += TAG_H + 12

        elif et == "warn":
            # Warning strip: left red bar + text
            strip_x = abs_x
            strip_y = abs_y
            strip_w = text_w
            strip_h = warn_f.size + 8
            # Light red background
            draw.rectangle((strip_x, strip_y, strip_x + strip_w, strip_y + strip_h),
                            fill=hex_to_rgb("#FEF0EE"))
            # Left accent bar
            draw.rectangle((strip_x, strip_y, strip_x + 3, strip_y + strip_h),
                            fill=hex_to_rgb(COLOR_SPICY_TEXT))
            # Text
            warn_display = "! " + ed
            while text_width(draw, warn_display, warn_f) > strip_w - 12 and len(warn_display) > 4:
                warn_display = warn_display[:-2] + "…"
            draw.text((strip_x + 10, strip_y + 4), warn_display, font=warn_f,
                      fill=hex_to_rgb("#A04030"))
            abs_y += strip_h + 4

    return card_h


# ============================================================
# Section header
# ============================================================
def draw_section_header(draw, cat_name, x, y, col_w):
    """Draw a category divider. Returns height consumed."""
    cx = x + col_w // 2
    # Light rule above
    draw.line((x + 30, y + 10, x + col_w - 30, y + 10),
              fill=hex_to_rgb(COLOR_BORDER_SUB), width=1)
    # Category text centered
    draw.text((cx, y + 28), cat_name.upper(), font=F_SEC_HDR,
              anchor="mm", fill=hex_to_rgb(COLOR_TEXT_MUTED))
    # Light rule below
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

# Determine column layout
max_page = max((d.get("page_index") or 1) for d in dishes) if dishes else 1
N_COLS = max(1, min(max_page, 4))

W = W_SINGLE if max_page == 1 else W_DOUBLE

# Group dishes per column → within each column by category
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

# Column geometry
SIDE_MARGIN = SIDE_PAD
COL_GAP_W   = 60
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
    """Return ordered list of (cat_name, [dish, ...]) with heights."""
    layout = []
    dummy_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for cat, cat_dishes in grouped_col.items():
        col_items = []
        for dish in cat_dishes:
            h = estimate_card_h(dish, col_w, multi_col)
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
            h += dh + CARD_GAP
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

    # Vertical separator between columns
    if col_idx > 0:
        sep_x = x_col - COL_GAP_W // 2
        for sy in range(TOP, TOP + content_H, 12):
            draw.line((sep_x, sy, sep_x, sy + 6),
                      fill=hex_to_rgb(COLOR_BORDER_SUB), width=1)

    for sec_idx, (cat, items) in enumerate(layout):
        if sec_idx > 0:
            y_cursor += SECTION_GAP

        # Section header
        sec_h = draw_section_header(draw, cat, x_col, y_cursor, col_w)
        y_cursor += sec_h

        for dish, _ in items:
            dish_idx = dishes.index(dish)
            card_h = draw_card(canvas, draw, dish, dish_idx,
                               x_col, y_cursor, col_w, multi_col, TMPDIR)
            y_cursor += card_h + CARD_GAP

# ---- Save ----
out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
n_cats = sum(len(cl) for cl in col_layouts)
print(f"Saved: {out}")
print(f"  Canvas: {W}x{canvas_H}  |  {N_COLS} col(s)  |  {n_cats} categories  |  {N} dishes")
