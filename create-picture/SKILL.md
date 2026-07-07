---
name: create-picture
description: AI角色/场景/道具生图技能。读取 Extract Stuff 技能输出的元素提取文件（.md），调用 Agnes AI 图像生成 API，为每个角色、场景、道具生成对应的设定图，保存到 Pictures 文件夹。角色使用角色设定板排版（3D 动漫次世代·Unreal Engine 5 风格），场景使用16:9横版，道具使用1:1方版。
---

# Create Picture — AI角色/场景/道具生图技能

## 工作流程

1. **读取元素提取文件** — 读取 Extract Stuff 技能输出的 `.md` 文件，自动解析角色/场景/道具信息
2. **构建提示词** — 根据每个元素类型使用特定模板构建 AI 生图提示词：
   - **角色**：角色设定板（3D 次世代、UE5、角色三视图 + 脸部特写 + 表情 + 手部 + 服饰细节，9:16 竖版）
   - **场景**：场景设定图（16:9 横版）
   - **道具**：道具设定图（1:1 方版）
3. **调用 Agnes AI API** — 调用 Agnes AI 图像生成 API
4. **保存图片** — 所有图片保存到 `Pictures/{项目名}/` 目录，同时生成清单文件

## 前置条件

### Agnes AI（⚠ 需要 IP 白名单）

当前 `api.agnesai.com` 需要添加机器 IP 到白名单才能连接。
请登录 Agnes AI 后台配置白名单。

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `AGNES_API_KEY` | **必需** Agnes AI API Key | — |
| `AGNES_BASE_URL` | 可选 API Base URL | `https://apihub.agnes-ai.com/v1` |
| `AGNES_MODEL` | 可选模型名 | `agnes-image-2.1-flash` |

> ⚠️ 该 skill 仅依赖 Agnes AI，不再支持 aiuxu.com 或 OpenAI 备选。

## 使用方式

```bash
# 方式1：设置环境变量（临时）
set AGNES_API_KEY=sk-xxxxx

# 方式2：使用项目内 .env（推荐）
# .env 文件路径: skills/create-picture/.env

# 运行
python skills/create-picture/scripts/create_picture.py ^
  --extract "元素提取_xxx.md" ^
  --output-dir "."
```

### 参数说明

| 参数 | 必需 | 说明 |
|------|:----:|------|
| `--extract` | ✅ | Extract Stuff 输出的元素提取文件路径（.md） |
| `--output-dir` | ❌ | Pictures 文件夹的上级目录（默认当前目录） |
| `--char-size` | ❌ | 角色图尺寸（默认 `1024x1792`） |
| `--scene-size` | ❌ | 场景图尺寸（默认 `1792x1024`） |
| `--prop-size` | ❌ | 道具图尺寸（默认 `1024x1024`，1:1） |
| `--skip-char` | ❌ | 跳过角色生成 |
| `--skip-scene` | ❌ | 跳过场景生成 |
| `--skip-prop` | ❌ | 跳过道具生成 |
| `--dry-run` | ❌ | 干运行，仅显示提示词不调用 API |

## 提示词模板

### 角色设定图

```
3D 动漫次世代角色设定图，电影级 CG 质感，超写实渲染，
Unreal Engine 5 风格，PBR 物理材质，全局光照，体积光，
柔和暖中性自然光，8K 超高清分辨率，真实人像皮肤（毛孔、
细微纹理、自然次表面散射），肤色自然冷调瓷白但不过度完美，
细腻哑光肤质，无油光无湿润感，自带通透柔光质感。
9:16 竖版构图，纯白极简背景，高级角色设定板排版，
左侧为大比例正面全身立绘，右侧上方为正面 / 侧面 / 背面三视图，
右侧中部为一张正面脸部大特写、底下为5张小图：不同表情特写
含1张侧面脸特写，左底部为手部细节展示，注意手部不能多或少
手指，需要清晰分明，右底部为衣服、首饰、头发等特写。
有配剑或武器工具的，展示一张完整小图。
生成图片：在同一张图中生成脸部特写，角色三视图，正面，侧面，
背面，同一人物，五官发型服饰完全一致，无崩坏，无变形，无扭曲，
全身立绘，站姿标准，结构严谨。
```

### 场景设定图

```
3D 动漫次世代场景设定图，电影级 CG 质感，超写实渲染，
Unreal Engine 5 风格...
16:9 横版构图，纯白极简背景。
```

### 道具设定图

```
3D 动漫次世代道具设定图，电影级 CG 质感，超写实渲染，
Unreal Engine 5 风格...
1:1 方形构图，纯白极简背景，道具居中展示。
```

## 生成流程示例

```bash
# Step 1: 先用 Extract Stuff 提取元素
python skills/extract-stuff/scripts/extract_stuff.py ^
  --script "剧本.md" --output-dir "."

# Step 2: 再用 Create Picture 生成图片
python skills/create-picture/scripts/create_picture.py ^
  --extract "*元素提取*.md" --output-dir "."
```

## 常见问题

- **API 调用失败**：确认 API key 有效、机器 IP 已加入 Agnes AI 白名单
- **图片尺寸不支持**：不同 API 服务商支持的尺寸不同，可通过 `--*-size` 参数调整
- **角色图崩手/多指**：提示词已包含"手部不能多或少手指"约束，但部分模型仍可能出问题
