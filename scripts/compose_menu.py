"""仿原 SPECIALS 菜单版式：左图 + 右文 + 右价 + 虚线分隔.

Usage: python3 compose_menu.py <work_dir>
  work_dir contains: recognize.json + dish_{i}_*.png/jpg
  output: <work_dir>/menu_compiled.png
"""
from PIL import Image, ImageDraw, ImageFont
import json, glob, os, sys

TMPDIR = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MV_WORK_DIR", ".")
recognized = json.load(open(f"{TMPDIR}/recognize.json"))
dishes = recognized["dishes"]
N = len(dishes)

# Canvas
W = 1200
ROW_H = 230
TOP = 180
BOTTOM = 60
H = TOP + N * ROW_H + BOTTOM

canvas = Image.new("RGB", (W, H), "#FFFFFF")
draw = ImageDraw.Draw(canvas)

# Fonts — macOS system
def font(path, size):
    try: return ImageFont.truetype(path, size)
    except: return ImageFont.load_default()

# Serif italic for elegance
G_REG  = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 38)
G_ITAL = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 38)
G_SMITAL = font("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", 22)
G_PRICE = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 30)
G_TITLE = font("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
# macOS PingFang.ttc is locked on recent versions; Hiragino Sans GB works fine
def ttc_font(path, size, index=0):
    try: return ImageFont.truetype(path, size, index=index)
    except: return ImageFont.load_default()
HIRAGINO = ttc_font("/System/Library/Fonts/Hiragino Sans GB.ttc", 22, index=0)

CURRENCY_SYMBOL = {"EUR": "€", "CNY": "¥", "USD": "$", "GBP": "£", "JPY": "¥"}

# Title
title = "S P E C I A L S"
draw.text((W//2, 90), title, font=G_TITLE, anchor="mm", fill="#1a1a1a")
draw.line((90, 145, W-90, 145), fill="#1a1a1a", width=2)

# Image dimensions
IMG_SIZE = 190
LEFT_MARGIN = 60
TEXT_X = LEFT_MARGIN + IMG_SIZE + 36
RIGHT_MARGIN = 60

for i, dish in enumerate(dishes):
    y = TOP + i * ROW_H

    # Find dish image (any png matching idx)
    img_path = None
    for png in glob.glob(f"{TMPDIR}/dish_{i}_*.png"):
        img_path = png
        break

    if img_path:
        try:
            dimg = Image.open(img_path).convert("RGB")
            dimg = dimg.resize((IMG_SIZE, IMG_SIZE), Image.LANCZOS)
            canvas.paste(dimg, (LEFT_MARGIN, y + 10))
        except Exception as e:
            print(f"  ! failed to load {img_path}: {e}")
    else:
        # placeholder gray box
        draw.rectangle(
            (LEFT_MARGIN, y+10, LEFT_MARGIN+IMG_SIZE, y+10+IMG_SIZE),
            outline="#bbb", width=2
        )
        draw.text(
            (LEFT_MARGIN+IMG_SIZE//2, y+10+IMG_SIZE//2),
            "图\n生成中",
            font=G_SMITAL, anchor="mm", fill="#999", align="center"
        )

    # Dish name (italic serif, original language)
    name = dish.get("name", "")
    draw.text((TEXT_X, y + 30), name, font=G_ITAL, fill="#1a1a1a")

    # Description (subtitle, smaller italic) — original German/English
    desc = (dish.get("description") or "").strip()
    if desc:
        # wrap manually if too long
        max_chars_per_line = 50
        lines = []
        words = desc.split(", ")
        cur = ""
        for w in words:
            if len(cur) + len(w) + 2 > max_chars_per_line:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + ", " + w) if cur else w
        if cur: lines.append(cur)
        for li, line in enumerate(lines[:3]):
            draw.text((TEXT_X, y + 85 + li*30), line, font=G_SMITAL, fill="#555")

    # Chinese summary below
    zh = dish.get("summary_zh", "")
    if zh:
        draw.text((TEXT_X, y + 175), zh, font=HIRAGINO, fill="#888")

    # Price (right-aligned) with currency symbol
    price = dish.get("price")
    currency = dish.get("currency", "")
    if price:
        ps = f"{int(price)},{round((price - int(price)) * 100):02d}" if isinstance(price, float) else f"{price},00"
        sym = CURRENCY_SYMBOL.get(currency, currency)
        label = f"{sym} {ps}" if sym else ps
        draw.text((W-RIGHT_MARGIN, y + 50), label, font=G_PRICE, anchor="rm", fill="#1a1a1a")

    # Dotted divider (between rows)
    if i < N - 1:
        for dx in range(LEFT_MARGIN, W-RIGHT_MARGIN, 6):
            draw.ellipse((dx, y+ROW_H-6, dx+2, y+ROW_H-4), fill="#999")

out = f"{TMPDIR}/menu_compiled.png"
canvas.save(out, quality=95)
print(f"Saved compiled menu: {out}")
print(f"  Size: {W}x{H}")
