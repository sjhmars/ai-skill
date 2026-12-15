---
name: vision-reader
description: >
  当 Claude Code 无法直接读取图片时，通过上传图片到 AI 聊天网站获取描述并返回。
  用户提到图片、截图、截图路径、image、screenshot、vision、看到图片、看图、识别图片时触发。
allowed-tools:
  - Bash
  - Glob
  - Read
---

# Vision Reader Skill

当用户提供图片文件路径，且当前模型无法直接读取图片（Read 返回 Unsupported Image）时，使用本技能降级处理。

## 首次安装（一次性）

skill 被加载后，Claude 自动执行（仅首次）：

1. 检查依赖是否已安装（`pip list | grep undetected-chromedriver`）
2. 如果未安装，运行 `bash install.sh`（检测 Python → 安装依赖）

## 使用流程

1. 用户提供图片路径并提问
2. 先尝试用 `Read` 工具读取图片
3. 如果 Read 返回 "Unsupported Image"，执行降级：
   ```bash
   python <技能目录>/vision_reader.py <图片路径> <提示词>
   ```
4. 将返回的描述文字呈现给用户

## 提示词优化

把用户的原始问题直接作为提示词传给脚本，例如：
- "这张图有几条数据" → `"请详细描述这张截图，并特别说明里面有几条数据记录"`
- "图里有没有错误信息" → `"请仔细查看这张截图，重点关注是否有错误信息"`

## 支持的浏览器

- **Google Chrome** — 优先
- **Microsoft Edge** — 备选
