#!/usr/bin/env bash
# menu-vision: 菜单图 → 中文摘要 + 推荐 + 合成图文菜单
# 用法: menu_vision.sh <image-path-or-url> [style]
#       style: photo (默认)
# 输出: <work_dir>/menu_compiled.png  并自动 open

set -e

BACKEND="${MENU_VISION_BACKEND:-https://backend-one-delta-77.vercel.app}"
WORKDIR=$(mktemp -d -t menu-vision-XXXXXX)
trap "echo '▸ work_dir: $WORKDIR'" EXIT

if [[ -z "$1" ]]; then
  echo "Usage: $0 <image-path-or-url> [style]"
  echo "  style: photo (default)"
  exit 1
fi

IMG="$1"
STYLE="${2:-photo}"

# 1) Encode image as base64
echo "▸ 读图：$IMG"
if [[ "$IMG" =~ ^https?:// ]]; then
  curl -sL "$IMG" | base64 | tr -d '\n' > "$WORKDIR/img.b64"
else
  IMG_PATH="${IMG/#\~/$HOME}"
  base64 -i "$IMG_PATH" | tr -d '\n' > "$WORKDIR/img.b64"
fi

# 2) Recognize (GPT-4o vision)
echo "▸ 识别菜单（~10s）..."
# Use --rawfile (reads from file path) to avoid "Argument list too long" on large images
jq -n --rawfile b64 "$WORKDIR/img.b64" '{imageBase64: $b64}' > "$WORKDIR/recognize_req.json"
curl -s -X POST "$BACKEND/api/recognize" \
  -H "Content-Type: application/json" \
  -d @"$WORKDIR/recognize_req.json" \
  -o "$WORKDIR/recognize.json"

ERR=$(jq -r '.error // empty' "$WORKDIR/recognize.json")
if [[ -n "$ERR" ]]; then
  echo "✗ 识别失败: $ERR"
  exit 1
fi

DISHES_COUNT=$(jq '.dishes | length' "$WORKDIR/recognize.json")
echo "  → $DISHES_COUNT 道菜"

if [[ "$DISHES_COUNT" -eq 0 ]]; then
  echo "✗ 没识别到菜，请确认图片是菜单"
  exit 1
fi

# 2.5) Personalize ranking against ~/.claude/skills/menu-vision/profile.json (if exists)
SCRIPT_DIR_INIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo ""
echo "▸ 个性化打星..."
python3 "$SCRIPT_DIR_INIT/personalize.py" "$WORKDIR"

echo ""
echo "=== 菜单摘要 ==="
jq -r '.dishes[] |
  "• \(.name) " +
  (if .recommend then "(" + ("★" * .recommend) + ")" else "" end) +
  "\n  " + (.summary_zh // .description // "") +
  (if .price then "  \(.currency // "")\(.price)" else "" end) +
  (if .personal_warnings and (.personal_warnings | length > 0) then "\n  " + (.personal_warnings | join(" ")) else "" end) +
  (if .personal_reasons and (.personal_reasons | length > 0) then "\n  → " + (.personal_reasons | join("; ")) else "" end)' "$WORKDIR/recognize.json"

# 3) Generate images — one HTTP call per dish in parallel (bypasses Vercel 60s function timeout)
echo ""
echo "▸ 生图：并行调 $DISHES_COUNT 个单菜请求（缓存命中秒返回）..."

gen_one() {
  local i="$1"
  local payload
  payload=$(jq --argjson i "$i" --arg style "$STYLE" \
    '{dishes: [.dishes[$i] | {name, canonical_name, description, image_prompt}], style: $style}' \
    "$WORKDIR/recognize.json")
  curl -s -X POST "$BACKEND/api/generate" \
    -H "Content-Type: application/json" -d "$payload" --max-time 60 \
    -o "$WORKDIR/gen_${i}.json"
  local name
  name=$(jq -r --argjson i "$i" '.dishes[$i].name' "$WORKDIR/recognize.json")
  local cache
  cache=$(jq -r '.results[0].from_cache // false' "$WORKDIR/gen_${i}.json" 2>/dev/null)
  local st
  st=$(jq -r '.results[0].status // "fail"' "$WORKDIR/gen_${i}.json" 2>/dev/null)
  local tag
  if [[ "$cache" == "true" ]]; then tag="[cache]"; else tag=""; fi
  echo "  ✓ [$i] $name $tag"
}
export -f gen_one
export WORKDIR BACKEND STYLE

for ((i=0; i<DISHES_COUNT; i++)); do gen_one "$i" & done
wait

# 4) Download each image (blob URL → png, or decode base64 data URI)
echo ""
echo "▸ 下载图片..."
python3 - <<PYEOF
import json, base64, urllib.request, os, ssl
WORKDIR = "$WORKDIR"
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

recognized = json.load(open(f"{WORKDIR}/recognize.json"))
for i, dish in enumerate(recognized["dishes"]):
    safe = dish["name"].replace("/","_").replace(" ","_")
    out_base = f"{WORKDIR}/dish_{i}_{safe}"
    try:
        d = json.load(open(f"{WORKDIR}/gen_{i}.json"))
        r = d["results"][0]
        url = r.get("imageDataUrl", "")
        if url.startswith("https://"):
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
                img = resp.read()
        elif url.startswith("data:"):
            img = base64.b64decode(url.split(",",1)[1])
        else:
            print(f"  ✗ [{i}] no url: {url[:60]}")
            continue
        ext = "jpg" if img[:2]==b"\xff\xd8" else "png"
        open(f"{out_base}.{ext}", "wb").write(img)
        print(f"  ✓ [{i}] {dish['name']} ({len(img)//1024}KB)")
    except Exception as e:
        print(f"  ✗ [{i}] {dish['name']}: {e}")
PYEOF

# 5) Compose final menu image
echo ""
echo "▸ 拼版..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/compose_menu.py" "$WORKDIR"

# 6) Open
MENU_IMG="$WORKDIR/menu_compiled.png"
if [[ -f "$MENU_IMG" ]]; then
  echo ""
  echo "▸ 完成: $MENU_IMG"
  if command -v open &>/dev/null; then open "$MENU_IMG"; fi
else
  echo "✗ 拼版失败"
  exit 1
fi
