---
name: creat-script
description: AI剧本创作技能。读取小说文件，提取开头内容（前1-2章/约3分钟），调用DeepSeek API生成标准影视剧本，保存为.md文件。剧本格式包括场景线、人物表、画面描述（▲）、VO画外音+搭配画面、特写标注（【特写】）、对白。Use when user wants to adapt a novel/story into a screenplay/script format, especially for short film or series opening scenes.
---

# Creat Script — AI剧本创作技能

## 工作流程

1. **读取小说** — 从 `.md` 文件中读取小说内容，自动剥离 YAML frontmatter
2. **DeepSeek 剧本生成** — 提取小说前1-2章内容（约3分钟影视长度），调用 DeepSeek API 按严格剧本格式改写
3. **保存输出** — 剧本保存为 `{小说标题}_剧本_{时间戳}.md`

## 前置条件

必须在环境变量中配置以下 API Key：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | **必需** | — |
| `DEEPSEEK_BASE_URL` | 可选 | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 可选 | `deepseek-chat` |

## 使用方式

```bash
python skills/creat-script/scripts/generate_script.py \
  --novel "C:\path\to\小说.md" \
  --output-dir "." \
  --episode 1
```

### 参数说明

| 参数 | 必需 | 说明 |
|------|------|------|
| `--novel` | ✅ | 小说文件路径（.md 格式） |
| `--output-dir` | ❌ | 输出目录（默认当前工作目录） |
| `--episode` | ❌ | 集数（默认 `1`） |
| `--title` | ❌ | 手动指定标题（默认从小说 frontmatter 或文件名提取） |

## 输出

生成的文件为 Markdown 格式（`.md`），文件名格式：`{小说标题}_剧本_{时间戳}.md`

### 输出剧本格式规范

```
{集}-{场} 日/夜、内/外、地点
人物：角色名（年龄）、角色名（年龄）
▲详细场景描述（环境、光线、氛围、动作、走位）
【出字幕：xxx】（可选）
▲【特写】关键部位/表情/道具（标注情绪关键点）
角色vo：画外音台词
搭配画面：与VO对应的画面描述
角色（动作/状态）：对白台词
```

## 格式要点

- **场景线**：`{集}-{场}` 编号 + 时间（日/夜/黄昏/黎明）+ 内外（内/外）+ 地点
- **人物线**：每场顶部列出本场所有出场人物，首次出现标注年龄
- **画面描述**（▲）：极详细，含光线、色调、环境声、人物动作细节、微表情
- **特写标注**（【特写】）：关键情绪节点、道具必须标注
- **VO + 搭配画面**：每句画外音必有「搭配画面」配对，VO台词严格来源于小说原文
- **对白**：口语化，标注角色当前动作/状态

## 示例

参考 user prompt 中的 `1-1` ~ `1-2` 剧本片段（天兽国驭兽场案例）。

## 常见问题

- **剧本内容超出前2章**：检查小说截取长度，脚本默认传入前6000字符
- **API调用失败**：确认 `DEEPSEEK_API_KEY` 有效且余额充足
- **特写标注不够**：可在 prompt 中强调特定角色的情绪节点
