# Menu Vision · 拍菜单变图

把菜单照片转成中英文菜品说明、价格和 AI 菜品示意图，合成一张 PNG。支持在 macOS 终端独立运行，或作为 Claude Code 技能使用。

## 1. 安装

需要 Python 3.9+ 和 Pillow。排版使用 macOS 字体。

```bash
git clone https://github.com/hui77anna/menu-vision-skill.git ~/.claude/skills/menu-vision
cd ~/.claude/skills/menu-vision
python3 -m pip install 'Pillow>=10'
```

## 2. 填入自己的 API Key

在 [OpenAI 控制台](https://platform.openai.com/api-keys) 创建有视觉识别和生图权限的密钥。需要可用的 API 余额。

**Mac 用户双击仓库里的「配置 API Key.command」**，在隐藏输入框里粘贴密钥，点击「保存」。如果系统阻止打开，或希望在终端输入，运行以下命令，粘贴密钥后回车（输入时不会显示字符）。

```bash
./scripts/menu_vision.sh --configure
```

重新运行即可更换。密钥以明文保存在本机 `~/.config/menu-vision/openai.key`（权限 600），不写入仓库。运行 `./scripts/menu_vision.sh --forget` 删除本机文件，不会撤销云端密钥。没有保存文件时会读取当前环境的 `OPENAI_API_KEY`，两者都没有时在交互终端提示输入。请勿将密钥发给聊天助手或提交到 Git。

## 3. 生成图文菜单

```bash
./scripts/menu_vision.sh ~/Desktop/menu.jpg
# 只给第一道菜配图
./scripts/menu_vision.sh ~/Desktop/menu.jpg --limit 1
```

也可以用无需跳转的 HTTPS 图片直链，或在 Claude Code 里输入 `/menu-vision ~/Desktop/menu.jpg`。请使用可信图片。脚本会打印临时输出目录，并在 Mac 打开 `menu_compiled.png`。需要长期保留时请另存。

菜单照片直接发给 OpenAI 的 gpt-4.1-mini，菜品描述交给 gpt-image-1.5。**费用从你自己的 API 账户扣除**。每次识别一次，默认只给前 3 道菜配图，其他菜保留文字。用 `--limit 8` 可调到最多 8 张。中途失败时，已完成的请求也可能计费。

可选：将 profile.example.json 复制到安装目录下的 profile.json，按需填写饮食偏好。偏好只在本地用于提醒。图片仅供参考，过敏原请向餐厅确认。
