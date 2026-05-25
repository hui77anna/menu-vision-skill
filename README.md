# menu-vision skill

把任意菜单照片（中/英/法/意/德/日等多语言）→ 识别每道菜 → 中文摘要 + 推荐度 → AI 生成菜品图 → 合成图文菜单。

**适合**：出国旅行看不懂菜单 / 国内文学化菜名（"蚂蚁上树"是啥）/ 给朋友推荐菜。

## 安装

需要的环境：
- macOS（Linux/Windows 需要改字体路径）
- Claude Code CLI
- 系统已装：`bash` / `curl` / `jq` / `python3` (>=3.9, 含 `Pillow`)

如果 Pillow 没装：
```bash
pip3 install Pillow
```

### 把 skill 装到 Claude Code

```bash
git clone git@github.com:hui77anna/menu-vision-skill.git ~/.claude/skills/menu-vision
chmod +x ~/.claude/skills/menu-vision/scripts/menu_vision.sh
```

Claude Code 重启后会自动 load 这个 skill。

## 用法

### 方式 A — 在 Claude Code 里自然触发

把菜单照片拖进对话 + 说：

> 识别这张菜单

Claude 会自动调用 menu-vision skill，输出：
1. 立刻显示文字识别结果（菜名 / 中文摘要 / 推荐度 / 价格）
2. 并行生图（缓存命中秒返回）
3. 合成一张 SPECIALS 风格图文菜单 PNG
4. 自动 `open` 在 Preview / 默认看图软件

### 方式 B — 直接命令行

```bash
~/.claude/skills/menu-vision/scripts/menu_vision.sh ~/Desktop/menu.jpg
```

支持本地路径或 HTTPS URL：

```bash
~/.claude/skills/menu-vision/scripts/menu_vision.sh https://example.com/menu.png
```

输出文件在 `mktemp` 临时目录，脚本退出时会 echo 路径。

## 后端

skill 调用一个已部署的 Vercel backend（默认 `https://backend-one-delta-77.vercel.app`）做识别 + 生图：
- `/api/recognize` — GPT-4o vision 识别 + 中文摘要
- `/api/generate` — OpenAI gpt-image-2 medium 生图 + Upstash Redis + Vercel Blob 永久缓存

跨菜单 canonical_name 归一缓存：不同店写法的"麻婆豆腐 / 老麻婆豆腐 / 麻辣豆腐"共享同一张图。

### 自定义 backend

如果你部署了自己的 backend：

```bash
export MENU_VISION_BACKEND="https://your-backend.vercel.app"
~/.claude/skills/menu-vision/scripts/menu_vision.sh menu.jpg
```

## 输出示例

合成菜单图（1200×1850 PNG）：
- 顶部 "S P E C I A L S" 标题
- 每道菜一行：左侧 AI 菜品图 + 中间菜名 / 副标题 / 中文摘要 + 右侧价格（含货币符号）
- 虚线分隔，仿 fine-dining 菜单版式

## 技术细节

- 识别：GPT-4o vision（多语言菜单，输出 JSON）
- 生图：OpenAI gpt-image-2 medium 质量
- 缓存：Upstash Redis index + Vercel Blob CDN 存图，90 天 TTL
- 并行调用：每道菜独立 HTTP 请求，绕开 Vercel hobby plan 60s function timeout
- 拼版：Python PIL，macOS 系统字体 Georgia (Italic) + Hiragino Sans GB（中文）

## 成本

- 第一次新菜：~$0.04/张 (medium quality)
- 缓存命中：$0
- 7 道菜首张冷启 menu：~$0.30
- 重复菜命中：~$0
- Vercel Blob 永久存储 + Upstash Redis 90 天 TTL

## License

MIT
