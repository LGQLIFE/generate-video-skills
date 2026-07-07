#!/usr/bin/env python3
"""
Creat Script - AI screenplay generation skill script.

Reads a novel file, extracts the opening content (~first 3 minutes equivalent),
and generates a screenplay using DeepSeek API following a strict format:

  Scene headings:  {集}-{场} 日/夜、内/外、地点
  Characters:      人物：xxx（年龄）、xxx（年龄）
  Description:     ▲详细场景描述
  Close-ups:       ▲特写：...
  Subtitle cards:  【出字幕：xxx】
  VO lines:        角色vo：台词
  Visual pairings: 搭配画面：...
  Dialogue:        角色（动作/状态）：台词

Environment variables:
  DEEPSEEK_API_KEY     - Required. DeepSeek API key.
  DEEPSEEK_BASE_URL    - Optional. Default: https://api.deepseek.com
  DEEPSEEK_MODEL       - Optional. Default: deepseek-chat
"""

import os
import sys
import json
import re
import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional
import urllib.request
import urllib.error
import ssl

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def call_api(
    api_key: str,
    messages: list,
    base_url: str,
    model: str,
    temperature: float = 0.7,
    max_tokens: int = 8192,
) -> Optional[str]:
    """Call any OpenAI-compatible chat completion endpoint."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode("utf-8")

    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=300) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body_err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API error {e.code}: {body_err}")
    except Exception as e:
        raise RuntimeError(f"Request failed: {e}")


SYSTEM_PROMPT = """你是一位专业的影视剧本编剧。你的任务是将小说内容转化为标准影视剧本格式。

## 核心要求
1. 只根据小说前1-2章的内容来写剧本（对应约3分钟的影视长度），不要在剧本中加入小说后面章节的内容
2. 严格遵循以下剧本格式，每场需仔细设计标注场景内所有人物，每个场景都有意义，节奏紧凑
3. 剧本画面描写极其详实，连人物微表情、光线变化、环境声响都要写清楚
4. VO（画外音）台词必须严格从小说原文中提取或改写，不得随意编造
5. 每一句VO台词都要配有对应的「搭配画面」说明
6. 重要情绪节点或关键道具必须标注【特写】
7. 出场角色需在每场顶部用「人物：」列出完整名单

## 剧本格式规范

```
{集数}-{场次序号} 日/夜、内/外、地点
人物：角色名（年龄）、角色名（年龄）、……
▲详细场景描述（环境、光线、氛围、人物动作、走位等）
【出字幕：xxx】（如有必要）
▲动作描述
▲【特写】关键部位/表情/道具
角色vo：画外音台词
搭配画面：对应的画面描述
角色（动作/状态）：对白
```

### 格式详解

**场景线**：`{集}-{场} 日/夜、内/外、地点`
- 第一集第一场为 `1-1`
- 日/夜表示时间段：日、夜、黄昏、黎明
- 内/外表示室内室外：内、外
- 地点具体写明场景名称

**人物线**：人物：姓名（年龄）、姓名（年龄）
- 每场顶部列出本场所有出场人物
- 首次出场的人物标注年龄

**画面描述**：以▲开头
- 描写要极其详实：包括光线（暖阳/阴霾/烛光/月光等）、色调、环境声、人物动作细节、表情微变化
- 重要情绪点用【特写】标注

**VO（画外音）**：角色vo：台词
- VO台词必须与小说原文保持一致，可以在保留原意的前提下微调以适配口语表达
- 每句VO后面必须跟**一行**「搭配画面：」来描述对应画面

**对白**：角色（动作/状态）：台词
- 对白前标注角色的当前动作或情绪状态
- 台词要口语化、自然

**字幕卡**：【出字幕：xxx】
- 用于交代时间地点等背景信息

### 示例输出

1-1 日、外、天兽国驭兽场
人物：江离（18岁）、白娇娇（18岁）、贵族少年若干、贵族少女若干、冰狼×8、江璎珞（18岁）
▲斗兽场上人声鼎沸，看台上坐满贵族少年、少女。
【出字幕：天兽国斗兽场】
▲8只浑身散发着冰系蓝光的冰狼，将浑身是血的江离团团围住，撕咬她的皮肉，江离身上皮开肉绽不断流血。
▲【特写】江离咬紧牙关，额头挂满冷汗，捏紧拳头。
江离vo：我是天兽国人人喊打的灾星，只因我生下来天象异变突遭日蚀，大祭司便断言我天生至阴不详，会给天兽国带来灾祸。
搭配画面：一个女婴出生，天象异常，突然变黑。
大祭司（惊呼）：此乃灾星，不可留。
江离vo：自此后，我便成了皇室之耻，是父皇母后不愿多看一眼的灾星女儿，任由万人践踏。十八年来，一直被锁在暗无天日的驭兽场，活的猪狗不如。
▲冰狼争先恐后张开血盆大口扑向江离。【特写】其中一头狼一口咬住江离手臂，撕下一块皮肉。
▲江离脸色发白，痛苦咬牙。
江离vo：他们为了羞辱我，每日让我与各种凶残神兽以命相搏，只有活下来，我才有饭吃。
▲江离抬起双眸，眼眸闪着红色光芒，紧紧咬牙。
江离vo：即便活的猪狗不如，我也从不反抗。
▲一条冰狼飞身跃起，张口血盆大口扑向江离喉咙。
江离（痛苦）vo：只因天兽国的子民，到了十八岁，便会觉醒命定配偶契约，二人一起孕育神兽。而我命定的配偶，是天兽国大祭司唯一的儿子战炎。
▲斗兽场高台上，战炎一袭黑发，肌肤白皙，身材高大，身穿金贵白狐披风，黑色圆领袍，他正温柔微笑看着斗兽场上的江离。（出字幕：九级驭兽师战炎）
江离（看向战炎、眼神逐渐温柔）vo：战炎是天兽国有史以来第一个九级驭兽战神，觉醒配偶契约后，只有我，能与他孕育出顶级神兽。这十八年，也只有他不嫌弃我。
搭配画面：江离被绑着，战炎温柔拿出一根鸡腿递给江离。
战炎：吃吧！要好好活着。
江离vo：他……便是我活下来的唯一信念。
▲高台上，十八岁少女白娇娇，肌肤白皙，身材高挑，身穿白色纱裙，她和一群贵族少年兴奋地看着这一幕。
白娇娇（拍手狂笑）：冰狼，快咬死这个灾星，反正她能长出新鲜血肉！（出字幕：天兽国郡主白娇娇）
贵族少年A：皇室怎么出了这种灾星，真是皇室之耻。
▲江离在血泊中抬起头，目光扫过高台上每一张脸，眼中是刻骨的恨意。
江离vo：今天，是我十八岁生辰，是我觉醒命定配偶的日子，等我跟战炎缔结配偶契约，诞下顶级神兽，我一定让你们百倍偿还我所受之辱。
▲【特写】江离收紧被铁链绑着的手指。

1-2 日、外、天兽国驭兽场
人物：江离（18岁）、冰狼×8
▲……
"""


def read_novel(path: str) -> str:
    """Read novel content from a markdown file, stripping YAML frontmatter."""
    content = Path(path).read_text(encoding="utf-8")
    # Strip YAML frontmatter (--- ... ---)
    content = re.sub(r'^---[\s\S]*?---\n*', '', content).strip()
    return content


def save_script(content: str, title: str, output_dir: str) -> str:
    """Save the generated script to a file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = re.sub(r'[\\/:*?"<>|]', '_', title.strip())
    filename = f"{safe_title}_剧本_{timestamp}.md"
    out_path = Path(output_dir) / filename
    header = f"""---
title: 「{title}」剧本
source: {title}
generated_by: Creat Script Skill
generated_at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
---

"""
    out_path.write_text(header + content.strip(), encoding="utf-8")
    return str(out_path.resolve())


def main():
    parser = argparse.ArgumentParser(description="Creat Script - novel to screenplay")
    parser.add_argument("--novel", required=True, help="小说文件路径 (.md)")
    parser.add_argument("--output-dir", default=".",
                        help="输出目录（默认当前目录）")
    parser.add_argument("--episode", default="1",
                        help="集数（默认1）")
    parser.add_argument("--title", default="",
                        help="替代小说标题（可选）")
    args = parser.parse_args()

    # Validate API
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY")
    if not deepseek_key:
        print("ERROR: DEEPSEEK_API_KEY 环境变量未设置", file=sys.stderr)
        sys.exit(1)

    deepseek_base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

    # Read novel
    novel_path = Path(args.novel)
    if not novel_path.exists():
        print(f"ERROR: 小说文件不存在：{args.novel}", file=sys.stderr)
        sys.exit(1)

    print(f"📖 读取小说：{novel_path.resolve()}")
    novel_content = read_novel(args.novel)

    # Try to extract title from frontmatter or filename
    title = args.title or novel_path.stem
    raw = Path(args.novel).read_text(encoding="utf-8")
    m = re.search(r'title:\s*[「《]?([^」》\n]+)[」》]?', raw)
    if m:
        title = m.group(1).strip()

    # Generate script
    print("🎬 正在生成剧本...")
    print(f"   集数：第{args.episode}集")
    print(f"   标题：{title}")
    print("=" * 60)

    user_prompt = f"""请将以下小说的开头内容（前1-2章，对应约3分钟影视长度），严格按照剧本格式改写成剧本。

小说原文：
---
{novel_content[:6000]}
---

注意：
1. 只改写小说前1-2章的内容，不要引入后面章节的情节
2. 剧本对应的集数为：第{args.episode}集
3. 场景号从 {args.episode}-1 开始编号
4. VO台词必须严格来源于小说原文，不可编造
5. 每个VO后面都要有「搭配画面」
6. 画面描写尽可能详细
7. 重要情绪点标注【特写】
8. 每场顶部列出本场所有人物"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    try:
        script = call_api(
            api_key=deepseek_key,
            messages=messages,
            base_url=deepseek_base,
            model=deepseek_model,
            temperature=0.6,
            max_tokens=8192,
        )
    except RuntimeError as e:
        print(f"ERROR: API 调用失败：{e}", file=sys.stderr)
        sys.exit(1)

    if not script:
        print("ERROR: 生成结果为空", file=sys.stderr)
        sys.exit(1)

    # Save
    out_path = save_script(script, title, args.output_dir)
    print(f"\n✅ 剧本已保存到：{out_path}")
    print(f"   总字符数：{len(script)}")


if __name__ == "__main__":
    main()
