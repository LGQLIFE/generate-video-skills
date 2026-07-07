---
name: creat-novel
description: 两阶段AI小说创作技能。先调用DeepSeek API完善创作模板，再调用豆包(火山引擎/Ark)模型生成完整小说并保存为.md文件。适用于用户想要创作从短篇到长篇的任何题材和风格的小说。Use when user requests novel/fiction/story writing, especially with specified genres (romance/mystery/xianxia/urban/school/sci-fi/ancient/horror/realistic) and styles. 输入参数包括：篇幅、题材、风格、主角设定、配角、世界观、核心冲突。
---

# Creat Novel — AI小说创作技能

## 工作流程

两阶段管线：

1. **DeepSeek 模板完善** — 将用户的基础设定输入到专业创作模板中，调用 DeepSeek API 对设定进行深度补充和细化（世界观扩展、人物弧光、伏笔设计、节奏建议等）
2. **豆包模型生成小说** — 将完善后的模板送进豆包（火山引擎/Ark），生成完整小说，输出格式为分章节的 `.md` 文件

## 前置条件

必须在环境变量中配置以下 API Key：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | **必需** | — |
| `DOUBAO_API_KEY` | **必需**（如需使用豆包生成） | — |
| `DOUBAO_BASE_URL` | 可选 | `https://ark.cn-beijing.volces.com/api/v3` |
| `DOUBAO_MODEL` | 可选 | `doubao-pro-32k` |
| `DEEPSEEK_BASE_URL` | 可选 | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 可选 | `deepseek-chat` |

> **注意**：若未配置 `DOUBAO_API_KEY`，脚本会自动降级使用 DeepSeek 作为生成模型。

## 使用方式

通过命令行调用脚本：

```bash
python skills/creat-novel/scripts/generate_novel.py \
  --length "短篇" \
  --genre "悬疑" \
  --style "暗黑" \
  --protagonist-name "陈默" \
  --protagonist-gender "男" \
  --protagonist-personality "沉默寡言、观察力极强的前刑警" \
  --protagonist-goal "寻找失踪妹妹的真相" \
  --supporting-chars "林薇-女法医-冷静理性-提供关键线索；赵局长-警方领导-老谋深算-暗中阻挠" \
  --world-bg "2025年南方都市，连绵雨季中的科技新城" \
  --core-conflict "表面是连环失踪案，实则牵扯出警界黑幕；反转点：真凶竟是受害者本人；结局：开放式" \
  --output-dir "."
```

### 参数说明

| 参数 | 必需 | 说明 |
|------|------|------|
| `--length` | ✅ | 篇幅：`短篇` / `中篇` / `长篇` |
| `--genre` | ✅ | 题材：`言情` `悬疑` `玄幻` `都市` `校园` `科幻` `古风` `惊悚` `现实` |
| `--style` | ✅ | 风格：`甜虐` `暗黑` `治愈` `爽文` `文艺` `硬核` |
| `--protagonist-name` | ✅ | 主角姓名 |
| `--protagonist-gender` | ❌ | `男` / `女` / `无`（默认`男`） |
| `--protagonist-personality` | ❌ | 主角性格（不填则由AI补充） |
| `--protagonist-goal` | ❌ | 核心执念/目标 |
| `--supporting-chars` | ❌ | 配角设定 |
| `--world-bg` | ❌ | 世界观背景 |
| `--core-conflict` | ❌ | 核心冲突+反转点+结局走向 |
| `--output-dir` | ❌ | 输出目录（默认当前目录） |
| `--deepseek-only` | ❌ | 仅执行模板完善，不生成小说 |

### 快捷用法

当用户只给了一段自然语言描述时，先解析提取参数，然后构造命令执行。例如：

用户说："帮我写一篇短篇悬疑小说，叫《雨夜追凶》，主角陈默是前刑警，找失踪妹妹"

→ 提取参数后执行：

```bash
python skills/creat-novel/scripts/generate_novel.py \
  --length "短篇" --genre "悬疑" --style "暗黑" \
  --protagonist-name "陈默" --protagonist-gender "男" \
  --protagonist-personality "前刑警，观察力强，沉默寡言" \
  --protagonist-goal "寻找失踪妹妹" \
  --supporting-chars "（AI自动补充）" \
  --world-bg "（AI自动补充）" \
  --core-conflict "（AI自动补充）" \
  --output-dir "."
```

## 输出

生成的文件为 Markdown 格式（`.md`），包含：

- YAML frontmatter（标题、篇幅、题材、风格等元数据）
- 分章节的完整小说正文

文件命名规则：以小说标题作为文件名（自动提取 `《》` 中的书名），保存在 `--output-dir` 目录。

## 常见问题

- **豆包 API 报错**：确认 `DOUBAO_API_KEY` 正确且火山引擎账号有对应模型的访问权限
- **小说被截断**：长篇可能会触及 token 上限，脚本会尽量用满 `max_tokens`。若仍截断，可考虑分 part 生成
- **DeepSeek 调用失败**：检查 `DEEPSEEK_API_KEY` 是否有效，余额是否充足
