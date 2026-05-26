---
name: menu-vision
description: 拍菜单变图。给一张餐厅菜单照片（中/英/法/意/西/日等多语言），自动识别每道菜、给中文摘要、生成菜品图。用 Claude Code 替代微信小程序，桌面/Lark 里随手用。后端复用 https://backend-one-delta-77.vercel.app。触发：用户给了菜单图（路径/URL/inline 粘贴）+ 说"识别菜单 / 看菜单 / 这菜啥意思 / menu vision / 拍菜单变图"，或直接 `/menu-vision <图片>`。
---

# menu-vision skill

## 用途

把任意菜单照片 → 识别每道菜 + 给中文摘要 + 推荐度 + AI 生成菜品图 → 在 Claude 对话里 markdown 渲染。

适合：出国旅行看不懂菜单 / 国内文学化菜名（"蚂蚁上树"是啥）/ 给朋友推荐菜。

## 触发条件

- 用户提供菜单图（图片路径、URL、或在 Claude.ai 里直接粘贴的图）
- **同时**说出意图："识别菜单 / 看菜单 / 这菜单是啥 / menu vision / 拍菜单变图 / 帮我看这个菜单"
- 或者直接 `/menu-vision <图片路径或 URL>`

## 不要触发

- 用户只是发了菜的图片但没说要识别（可能就是分享美食）
- 用户在讨论菜谱（用 agent-reach 搜菜谱去）
- 用户问"今天吃啥"（不是识别需求）

## Onboarding（首次触发必走）

skill 触发后，**先检查** `~/.claude/skills/menu-vision/profile.json` 是否存在：

```bash
test -f ~/.claude/skills/menu-vision/profile.json
```

**如果不存在**：先用 `AskUserQuestion` 工具问 4 个问题，再写入 profile.json，之后才进入识别流程。**不要静默跳过**——没有 profile 就丢失了个性化打星这一核心能力。

### 4 个 onboarding 问题

按这个 schema 调 `AskUserQuestion`：

| 题号 | header | 类型 | 选项 |
|---|---|---|---|
| 1 | Spicy | single | 不辣 (0) / 微辣 (1) / 中辣 (2) / 较辣 (3) |
| 2 | Allergens | multi | 无 / 花生 peanut / 海鲜 seafood / 乳制品 dairy / 麸质 gluten / 坚果 tree_nut / 鸡蛋 egg / 大豆 soy |
| 3 | Diet | multi | 无 / 素食 vegetarian / 严格素食 vegan / 清真 halal |
| 4 | Style | multi | 鲜咸味 / 麻辣 / 酸甜 / 清淡 |

收到答案后，把"不辣 (0)" 这种 label 解析成对应数字 / enum，写入 profile.json：

```json
{
  "max_spicy": 1,
  "allergens": ["seafood"],
  "dietary_restrictions": ["vegetarian"],
  "flavor_preferences": ["咸鲜", "麻辣"],
  "disliked_ingredients": [],
  "budget_per_dish": null
}
```

**用户说"重新设置口味"或"忘掉我的偏好"** 时，删除 profile.json 重新走一遍 onboarding。

---

## 工作流（严格按顺序）

### Step 1：图片输入处理

用户可能给：
- 本地路径：`~/Desktop/menu.jpg`
- HTTP URL：`https://...menu.png`
- Claude.ai 里 inline 粘贴的图

读取并 base64 编码：

```bash
# 本地文件
base64 -i "$IMAGE_PATH" | tr -d '\n' > /tmp/menu_b64.txt

# URL
curl -sL "$URL" | base64 | tr -d '\n' > /tmp/menu_b64.txt
```

### Step 2：调 recognize API 识别菜单

```bash
curl -s -X POST https://backend-one-delta-77.vercel.app/api/recognize \
  -H "Content-Type: application/json" \
  -d "{\"imageBase64\":\"$(cat /tmp/menu_b64.txt)\"}" \
  > /tmp/menu_recognized.json
```

返回结构（每道菜含）：

**核心展示字段**（compose 直接渲染）：
- `name` 原文菜名（compose 中以 Georgia Italic 大字呈现）
- `name_zh` 3-10 字中文菜名翻译（紧贴 name 下方灰字）
- `name_en` 英文菜名（仅当 != name 时显示，Times Italic 灰字）
- `summary_zh` 句式描述（如"天妇罗虾配甜辣酱和酱油"，不是逗号列表也不是评价）
- `summary_en` 同上英文版
- `page_index` 物理页位置（双面菜单驱动双栏自适应）
- `category` 分类（CLASSICS / BORGO SIGNATURE 等，section header 用）
- `price` + `currency` （**菜单字面才填**，没标返回 null，绝不估算）

**视觉信号字段**（compose 渲染为色点/圆圈/tag）：
- `serving_temperature` cold/hot/room_temperature → 菜名左侧色点（蓝/红/灰）
- `main_ingredient` meat/seafood/vegetable/egg/tofu/noodle/rice/soup/dessert/mixed → 彩色 tag
- `spicy_level` 0-3 + `flavor` → 红色辣度点 + 口味组合 tag（硬数据约束：ingredients/name 含辣关键词才允许 ≥1）
- `dietary_tags` vegetarian/vegan/gluten_free/contains_nuts/contains_alcohol/halal/kosher → 圆圈 icon

**安全字段**（personalize.py 警告驱动）：
- `allergens` peanut/seafood/dairy/gluten/tree_nut/egg/soy（**硬数据约束**：ingredients 含对应食材才标，否则强制 []）
- `ingredients` 食材中文数组（4-6 项，前 3 主食材 + 第 4-6 工艺词，驱动主食材推断 + 警告匹配）

**算法内部字段**（不渲染，但影响个性化）：
- `canonical_name` 标准菜名（缓存归一）
- `cooking_method` 烹饪方式（个性化算法用，不显示）
- `portion_size` / `calorie_level` 保留向后兼容（不渲染）
- `classic_score` 0-10 经典度
- `restaurant_inferred_style` 餐厅风格 enum（驱动 image_prompt 摆盘）
- `image_prompt` 英文生图 prompt
- `description` 菜单字面副标题

**Step 3.4 写入**：
- `web_review` 25-40 字真实评价（可能为 null）
- `web_recommendation` recommend/neutral/skip/null

### Step 3：先把识别结果展示给用户

**别等图生成完才显示**——文字部分秒级返回，立刻 render：

```markdown
## 识别到 N 道菜

### 原文菜名（中文菜名）
含：食材1、食材2、食材3...
口味 · 价格 · 食材类型
```

并告知用户："图片生成中，约 30 秒/5 道菜，请稍等..."

### Step 3.4：每道菜 WebSearch 评价（新）

在展示识别结果之后、生图之前，对每道菜获取真实网友评价。

**流程**：

1. **并行查缓存**：对 recognize.json 的每道菜，并行 GET backend：
   ```bash
   curl -s "https://backend-one-delta-77.vercel.app/api/dish-review?canonical_name=Eggs+Benedict"
   # 返回 {"cached": true/false, "data": {...} or null}
   ```

2. **缓存命中** → 直接写回 dish 的 `web_review` + `web_recommendation` 字段。

3. **缓存 miss 的菜** → invoke `WebSearch` 工具，每道菜独立搜索：
   ```
   query = "{canonical_name} {restaurant_name?} 评价 推荐"
   # 例：query = "Eggs Benedict Borgo Egnazia 评价 推荐"
   # 若无 restaurant_name：query = "Eggs Benedict breakfast 评价"
   ```
   取搜索结果前 5 条（title + snippet），不需要完整页面内容。

4. **批量 POST 合成评价**：把所有缓存 miss 的菜及其搜索结果一次 POST 给 backend：
   ```bash
   curl -s -X POST https://backend-one-delta-77.vercel.app/api/dish-review \
     -H "Content-Type: application/json" \
     -d '{
       "dishes": [
         {
           "canonical_name": "Eggs Benedict",
           "restaurant_name": "Borgo Egnazia",
           "search_results": [
             {"title": "...", "snippet": "...", "url": "..."},
             ...
           ]
         }
       ]
     }' > /tmp/dish_reviews.json
   # 返回 {"results": [{"canonical_name": "...", "web_review": "...", "web_recommendation": "recommend"}]}
   ```

5. **写回 recognize.json**：把所有 dish 的 web_review + web_recommendation 写入对应 dish 对象，然后保存文件：
   ```python
   # 伪代码
   for dish in dishes:
       review = reviews_map.get(dish["canonical_name"])
       if review:
           dish["web_review"] = review["web_review"]
           dish["web_recommendation"] = review["web_recommendation"]
   ```

**注意事项**：
- WebSearch 只对缓存 miss 的菜触发，命中的秒返回不搜索
- 搜索结果为空或无关 → backend 返回 web_review: null，前端不渲染评价行（正常）
- 整个 Step 3.4 耗时约 3-8 秒（并行搜 + 一次 GPT-4o 合成），不阻塞图片生成
- 搜索 query 用英文菜名 + 中文关键词（评价/推荐）效果更好

### Step 3.5（可选）：餐厅识别 + 全网搜索增强

`recognize.json` 顶层有个 `restaurant` 字段：

```json
"restaurant": {
  "name": "推断的店名 or null",
  "confidence": 0-100,
  "location_hint": "...",
  "tier": "fine_dining / casual / ...",
  "evidence": "为什么这么猜"
}
```

**仅当 `confidence ≥ 70` 时**，做这一步增强（否则跳过）：

1. 用 `WebSearch` 工具查一次：
   ```
   query = f"{restaurant.name} 招牌菜 必点 评价"
   ```
2. 提炼搜索结果（米其林状态 / 招牌菜 / 整体口碑 / 地域风格），合成 50-80 字中文 blurb
3. 把 blurb 写回 `recognize.json` 的 `restaurant.blurb` 字段
4. 后续 `compose_menu.py` 会自动在 SPECIALS 标题下方画一个 banner，显示店名 + blurb

**不要做的**：
- 不要对每道菜单独搜索（搜索结果质量差，且小红书反爬）
- 不要在 confidence < 70 时硬搜（信号会很噪）
- 不要把 blurb 写超过 80 字（banner 只画 2 行）

### Step 4：调 generate API 分批生图

**每批最多 5 道菜**（后端硬限制）。如果菜多，多次调用。

```bash
# 准备 dishes payload（含 canonical_name + image_prompt，canonical_name 触发跨菜单缓存归一）
jq -c '[.dishes[0:5] | .[] | {name, canonical_name, description, image_prompt}]' /tmp/menu_recognized.json > /tmp/batch1.json

curl -s -X POST https://backend-one-delta-77.vercel.app/api/generate \
  -H "Content-Type: application/json" \
  -d "{\"dishes\":$(cat /tmp/batch1.json),\"style\":\"photo\"}" \
  > /tmp/batch1_result.json
```

返回每道菜含：
- `imageDataUrl` —— 图 URL（Vercel Blob）或 base64 data URI
- `from_cache` —— true 表示秒返回的缓存命中
- `status` —— success / failed

### Step 5：每批完成后立刻渲染图

不要等所有批次都完才一起渲染。每完成一批，把该批的图 inline 插入对应菜下面：

```markdown
![菜名](URL)
```

如果是 `data:image/png;base64,...` 这种 inline base64，Claude.ai 网页版能直接显示。

### Step 6：最终输出 — 调用 compose_menu.py 生成菜单图

**调用方式**：
```bash
python3 ~/.claude/skills/menu-vision/scripts/compose_menu.py <work_dir>
```

`work_dir` 须含 `recognize.json` + `dish_{i}_*.png/jpg`。输出 `<work_dir>/menu_compiled.png`。

**输出版式（当前 design language）**：

- **白底**（`#FFFFFF`）+ 米色细虚线菜间分隔
- **顶部** "MENU" 标题（Georgia 56px） + 横线 + restaurant banner（confidence ≥ 70 时）
- **布局**：根据 page_index 自适应——
  - 全部 page=1 → 单栏 1280 宽
  - 出现 page=2 → 双栏 1600 宽（左 page1 / 右 page2）
  - 三折页 → 三栏（按需放大）
- **每道菜**（从上到下）：
  - 大图 380px 高（4:3 aspect，aspectFill 居中裁切）
  - 分类标签（如 "CLASSICS"，14px Hiragino 灰字 uppercase）
  - **菜名行**：色点（温度 6px 直径）+ Georgia Italic 32px 菜名 + dietary 圆圈（V/VG/GF/N/A/H/K 22px 直径填色圆圈）
  - 中文翻译（15px Hiragino 灰）
  - 英文菜名（仅当 != name 时，13-15px Times Italic 灰）
  - **summary_zh 句式**（16px Hiragino 中灰，如"天妇罗虾配甜辣酱和酱油"）
  - **彩色 tag 行**：
    - 食材主类（main_ingredient 决定颜色：肉 #F5E6DC / 海鲜 #DCE9F0 / 蔬菜 #DDF0DC / 蛋 #FBF3D0 等）
    - 辣度+口味 tag（spicy_level ≥1 时红点+口味；=0 时只显示 flavor）
    - 价格 tag（sage 绿字 #8A9E7A + 浅黄底，仅当 price 非 null）
  - 个性化警告（红字带左红条，仅当 personal_warnings 非空）
  - 米色细虚线分隔下一道菜

**不再渲染**（已删，但字段保留）：
- 星级 ★（v4 用户取消）
- recommend_reason 灰字（用户嫌套话）
- 食材列表"含：xx、yy、zz"（被 summary_zh 句式替代）
- portion_size / calorie_level / cooking_method tags（PM 审查删，信噪比太低）

## 注意事项

### 性能 + 成本
- 识别约 8-12 秒（GPT-4o vision）
- 生图：**OpenAI gpt-image-2 medium**（cost/quality 平衡），每张 ~10-15s + **每张 $0.04**
- 每批 5 道并发，总耗时 ≈ 10s + ceil(N/5) × 30s
- 缓存命中（canonical_name 归一）→ ~1s + $0
- 8 道菜首次全冷启 ≈ $1.36，重复菜全部 0 成本

### 错误处理
- 429 quota exceeded → 提示用户 OpenAI 账户额度不足
- 500 from backend → 重试 1 次再放弃
- 单道菜 failed → 整体继续，跳过该菜并标注 "暂无图"

### 风格切换
默认 `style=photo`（写实白底）。用户说"水彩 / 手绘" → `style=watercolor`。

### 一次最多 20 道菜
后端 cap，超过的截断 + 告知用户。

## 用户体验

- **快**：文字摘要 < 12s 就出，让用户立刻能看
- **渐进**：图片一张张冒，别全憋着
- **可读**：用 markdown 表格 / 卡片，不要堆原始 JSON
- **简洁**：不要 echo 每个 curl 的原始输出，直接给最终结果

## 不要做的

- 不要装 Python / pip 包（用 bash + curl + jq 就够）
- 不要修改后端代码（这是 skill 客户端，后端是独立部署的）
- 不要把 base64 长字符串显示给用户（污染对话）
- 不要做"等 30 秒才显示一切"—— 渐进式渲染是产品核心体验

## 已知坑（每次修改 compose_menu.py 前必看，不要重蹈）

### 坑 1：CJK 菜名渲染成方框 □□□□

**触发**：菜单是纯中文 / 日文 / 韩文，菜名字段含 CJK 字符。

**原因**：菜名默认用 `Georgia Italic` 字体（追求 fine-dining paper menu 风），但 **Georgia 没有 CJK glyph**，PIL 渲染为豆腐方框。

**修复（已实施）**：`compose_menu.py` 用 `_has_cjk(name_str)` 判断，含 CJK 时 swap 为 `Songti.ttc index=1`（Bold weight）。Songti 既支持中文又有衬线感，跟 Georgia 风格协调。

**未来扩展**：日文菜单（含平假名/片假名）也走同一路径，Songti 能渲染 Hiragana / Katakana。韩文（Hangul）Songti 不一定支持，需要额外加 `Apple SD Gothic Neo` fallback。

### 坑 2：name 跟 name_zh 内容相同导致重叠

**触发**：中文菜单的 dish.name = "红炖龙趸"，GPT-4o 也填 name_zh = "红炖龙趸"（中文菜名不需要翻译）。

**原因**：compose 先画 name 大字，紧接着画 name_zh 小字。两者文字相同+位置紧贴 = 视觉重叠。

**修复（已实施）**：`if name_zh and name_zh != name_str` —— 相同时跳过 name_zh 渲染。

**类似 pattern**：name_en 已有同样判断 `name_en.lower() != name_str.lower()`，保持一致。

### 坑 3：CJK 字符渲染高度超出 `font.size` 边界

**触发**：菜名是中文，下一行（name_en italic 或 name_zh）紧贴菜名底部叠加。

**原因**：PIL 用 `font.size` 计算 cur_y 增量，但**中文字 Songti 实际渲染上下溢出 baseline 约 5-8px**（vs ASCII 字符贴 baseline）。GAP_NAME_ZH=2 对英文菜名够，对中文菜名不够。

**修复（已实施）**：`GAP_NAME_ZH = 10`（vs 之前 2），CJK 余量足够。

**通用规则**：所有 CJK 文本行下方 padding 至少 `font.size * 0.3`（不要直接 +2/+4）。

### 坑 4：图片 aspectFill 居中裁切导致碗沿被切

**触发**：OpenAI gpt-image-2 输出 1024×1024 正方形图，compose 用 4:3 区域 aspectFill 显示 → 上下各切掉 ~25%。

**修复（已实施）**：改用 **aspectFit**（scale = min 而非 max），图按比例缩到完整显示，多余空间用 canvas 同色背景填充（不可见）。`fallback_bg = COLOR_CANVAS`。

### 坑 5：template string 反引号破坏 backend prompt

**触发**：在 backend `recognize/route.ts` 的 SYSTEM_PROMPT 里写 markdown code block 用反引号 `\`...\``。整个 SYSTEM_PROMPT 是 template string 用反引号包，内部反引号会闭合 string。

**修复**：prompt 里**不要用反引号**包代码示例。改用普通引号或括号。

### 坑 6：菜单图路径含中文 / 空格 导致 base64 / cp 失败

**触发**：用户拍菜单存到 `~/Desktop/截屏xxx.jpeg`，shell 命令路径里有中文 + 空格 + macOS App Management 权限。

**修复**：进入 menu_vision.sh 前先 `cp` 到 `/tmp/qa.jpg`（纯 ASCII 路径），避开 shell 转义 + 权限问题。

### 坑 7：jq --arg 传超大 base64 触发 "Argument list too long"

**触发**：图片大（> 200KB base64）+ 用 `jq -n --arg b64 "$(cat ...)"` 通过命令行参数传，超过 shell ARG_MAX (256KB)。

**修复（已在 menu_vision.sh）**：用 `jq --rawfile b64 path` 从文件读，绕开命令行参数限制。

## 后端 API 参考

- Recognize: `POST https://backend-one-delta-77.vercel.app/api/recognize`
- Generate: `POST https://backend-one-delta-77.vercel.app/api/generate`
- 完整字段定义看 `/Users/huihanqi/docs/prd/dish-info-architecture.md`

## 分发给别人（领导/同事）

skill 是纯 markdown + bash，分发 3 步：

1. **拷贝 skill 目录**：把 `~/.claude/skills/menu-vision/` 整个发给对方（zip 或 git）
2. **对方放进自己的 Claude Code skill 目录**：`~/.claude/skills/menu-vision/`
3. **对方直接 `/menu-vision <图片路径>` 触发**

不需要部署 / 不需要 API key 配置——脚本直接调你部署好的 Vercel backend，生图费用由 backend 的 OpenAI 账户付（你的钱）。

如果不想让别人白嫖你的 OpenAI 余额：
- 在 backend 加一个简单的 `Authorization: Bearer <token>` 校验
- 给每个领导发不同的 token 限额
- 或者在 backend 加 IP/UA 白名单
