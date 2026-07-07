---
name: generate-video-skills
description: 全流程影视创作编排技能。根据用户对故事的描述，串行调度 creat-novel → creat-script → extract-stuff → story-board → create-picture 五个子技能，一键生成小说、剧本、元素提取、分镜和参考图。Use when user asks to (1) generate a complete film/TV production pipeline from a story idea, (2) create novel+script+storyboard+reference images in one go, (3) automate the end-to-end creative production workflow, (4) convert a story concept into visual production assets.
---

# Generate Video Skills — 全流程影视创作编排

## 管线概览

```
用户描述 → [1] 小说 → [2] 剧本 → [3] 元素提取 → [4] 分镜 → [5] 参考图
```

五步全部串行执行，前一步产物作为后一步输入，不可并行。每一步结束后可向用户确认是否继续。

## 前置条件

所有子技能需要的 API Key：

| 变量 | 用途 | 使用阶段 |
|------|------|----------|
| `DEEPSEEK_API_KEY` | DeepSeek API | 步骤 1-4 |
| `DOUBAO_API_KEY` | 豆包（火山引擎） | 步骤 1（可选，无则降级 DeepSeek） |
| `AGNES_API_KEY` | Agnes AI 生图 | 步骤 5 |

> 至少需要 `DEEPSEEK_API_KEY`。步骤 5 若未配置 Agnes AI 可先行跳过。

## 使用方式

### 方式一：编排脚本一键运行

```bash
python skills/generate-video-skills/scripts/generate_video_pipeline.py \
  --title "雨夜追凶" \
  --length "短篇" --genre "悬疑" --style "暗黑" \
  --protagonist-name "陈默" --protagonist-goal "寻找失踪妹妹" \
  --core-conflict "连环失踪案牵出警界黑幕" \
  --output-dir "." \
  --auto
```

| 参数 | 必需 | 说明 |
|------|:----:|------|
| `--title` | ❌ | 小说标题 |
| `--length` | ✅ | 短篇 / 中篇 / 长篇 |
| `--genre` | ✅ | 言情 / 悬疑 / 玄幻 / 都市 / 校园 / 科幻 / 古风 / 惊悚 / 现实 |
| `--style` | ✅ | 甜虐 / 暗黑 / 治愈 / 爽文 / 文艺 / 硬核 |
| `--protagonist-name` | ✅ | 主角姓名 |
| `--protagonist-goal` | ❌ | 主角核心目标 |
| `--core-conflict` | ❌ | 核心冲突+反转点+结局 |
| `--output-dir` | ❌ | 输出目录（默认当前目录） |
| `--auto` | ❌ | 全自动模式，不询问直接跑完 |
| `--interactive` | ❌ | 交互式收集每个参数 |
| `--novel PATH` | ❌ | 跳过步骤1，使用已有小说 |
| `--script PATH` | ❌ | 跳过步骤1-2，使用已有剧本 |
| `--extract PATH` | ❌ | 跳过步骤1-3，使用已有元素提取 |
| `--skip-novel/script/extract/storyboard/picture` | ❌ | 跳过指定步骤 |

### 方式二：AI Agent 手动编排

当用户用自然语言描述故事需求时，按以下步骤执行：

#### Step 1：解析用户输入

从用户描述中提取关键参数，缺失项按以下规则推断：
- 未指定题材 → 从故事内容推断（如"破案"→悬疑，"修仙"→玄幻）
- 未指定风格 → 根据题材推荐默认（悬疑→暗黑，言情→甜虐，科幻→硬核）
- 未指定篇幅 → 默认短篇
- 未指定世界观/配角/冲突 → 留空，由 creat-novel 的 DeepSeek 模板完善阶段自动补充

#### Step 2：逐步执行

每一步的执行方法：

**步骤 1 — creat-novel（生成小说）**
```powershell
python skills/creat-novel/scripts/generate_novel.py `
  --length "短篇" --genre "悬疑" --style "暗黑" `
  --protagonist-name "陈默" --protagonist-goal "寻找失踪妹妹" `
  --core-conflict "连环失踪案牵出警界黑幕" `
  --output-dir <dir>
```
→ 输出：`{标题}.md`

**步骤 2 — creat-script（生成剧本）**
```powershell
python skills/creat-script/scripts/generate_script.py `
  --novel "<步骤1输出的.md>" `
  --output-dir <dir>
```
→ 输出：`{标题}_剧本_{timestamp}.md`

**步骤 3 — extract-stuff（提取元素）**
```powershell
python skills/extract-stuff/scripts/extract_stuff.py `
  --script "<步骤2输出的剧本.md>" `
  --output-dir <dir>
```
→ 输出：`{标题}_元素提取_{timestamp}.md`

**步骤 4 — story-board（分镜处理）**
```powershell
python skills/story-board/scripts/story_board.py `
  --script "<步骤2输出的剧本.md>" `
  --output-dir <dir>
```
→ 输出：`StoryBoard_{标题}_{timestamp}.md`

**步骤 5 — create-picture（生成参考图）**
```powershell
python skills/create-picture/scripts/create_picture.py `
  --extract "<步骤3输出的元素提取.md>" `
  --output-dir <dir>
```
→ 输出：`Pictures/{项目名}/` 目录下的角色图、场景图、道具图

#### Step 3：确认与异常处理

- **步骤完成后**（非 `--auto` 模式）：展示产物摘要，询问"是否继续下一步？"
- **步骤失败时**：报告错误信息，让用户选择"重试 / 跳过此步 / 终止流程"
- **API Key 缺失时**：在执行对应步骤前提醒用户配置对应环境变量
- **用户中途需调整**：支持从任意断点重新开始（用 `--novel` / `--script` / `--extract` 参数传入已有产物）

### 输出产物清单

执行完整个管线后，`output-dir` 下会生成：

```
output-dir/
├── 雨夜追凶.md                    # 小说
├── 雨夜追凶_剧本_20260706_200000.md  # 剧本
├── 雨夜追凶_元素提取_20260706_200500.md  # 角色/场景/道具提示词
├── StoryBoard_雨夜追凶_20260706_201000.md  # 分镜
└── Pictures/
    └── 雨夜追凶/
        ├── 陈默_角色设定图.png
        ├── 林薇_角色设定图.png
        ├── 雨夜街道_场景图.png
        └── 手电筒_道具图.png
```

## 常见场景示例

### "帮我根据一句话故事生成完整的影视创作资产"

用户说：*"我想做一个古风玄幻短剧，女主角苏瑶是剑宗最后传人，要为师父报仇"*

→ AI Agent 解析参数后执行：
```powershell
python skills/generate-video-skills/scripts/generate_video_pipeline.py `
  --title "剑宗遗孤" --length "短篇" --genre "玄幻" --style "爽文" `
  --protagonist-name "苏瑶" --protagonist-gender "女" `
  --protagonist-personality "冷傲倔强，剑宗最后传人" `
  --protagonist-goal "为师父报仇" `
  --core-conflict "仇人竟是失散多年的亲生父亲" `
  --output-dir "." --auto
```

### "从已有小说开始，只生成后面的部分"

用户说：*"这篇小说我已经写好了，帮我生成剧本、元素提取、分镜和参考图"*

→ 使用 `--novel` 跳过步骤1：
```powershell
python skills/generate-video-skills/scripts/generate_video_pipeline.py `
  --novel "C:\path\to\小说.md" `
  --output-dir "." --auto
```

### "只要小说、剧本和分镜，不生成图片"

用户说：*"先不用生图，前面的都跑一下"*

→ 添加 `--skip-picture`：
```powershell
python skills/generate-video-skills/scripts/generate_video_pipeline.py `
  ... --skip-picture --auto
```

## 注意事项

- **DeepSeek API 额度**：步骤 1-4 共调用 4 次 DeepSeek API，确保余额充足
- **豆包 API**：步骤1若未配置 `DOUBAO_API_KEY`，会自动降级用 DeepSeek 生成小说（质量可能略低）
- **Agnes AI 白名单**：步骤5生图需要机器IP在 Agnes AI 白名单中，否则会超时失败
- **文件覆盖**：同一标题多次运行时旧文件不会被覆盖（时间戳不同），需手动清理
- **中文路径**：Windows 下路径含中文可能引发编码问题，建议使用全英文路径的输出目录
