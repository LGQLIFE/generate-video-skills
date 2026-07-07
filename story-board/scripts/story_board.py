#!/usr/bin/env python3
"""
Story Board - AI script-to-storyboard skill.

Reads a screenplay/script file, calls DeepSeek API to generate
professional storyboard frames. Each frame is exactly 15 seconds,
with frame number, shot type, camera movement, composition,
character expressions/dialogue, sound effects, and BGM mood.

Output format: well-structured markdown storyboard.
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
    temperature: float = 0.3,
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


SYSTEM_PROMPT = """你是一位专业影视分镜师（Storyboard Artist），精通短剧/影视剧的分镜设计，擅长将剧本视觉化、节奏化。你的任务是严格按照用户要求将完整剧本拆分为分镜脚本。"""


def read_script(path: str) -> str:
    """Read script content from a file, stripping YAML frontmatter."""
    content = Path(path).read_text(encoding="utf-8")
    # Strip YAML frontmatter (--- ... ---)
    content = re.sub(r'^---[\s\S]*?---\n*', '', content).strip()
    return content


def get_script_title(path: str) -> str:
    """Extract title from frontmatter or filename."""
    raw = Path(path).read_text(encoding="utf-8")
    # Try frontmatter title
    m = re.search(r'title:\s*[「《]?([^」》\n]+)[」》]?', raw)
    if m:
        return m.group(1).strip()
    # Try quoted title in content
    content = re.sub(r'^---[\s\S]*?---\n*', '', raw).strip()
    m2 = re.search(r'《([^》]+)》|「([^」]+)」', content[:300])
    if m2:
        return m2.group(1) or m2.group(2)
    # Fallback to filename
    return Path(path).stem


def save_storyboard(content: str, title: str, output_dir: str) -> str:
    """Save the storyboard to a file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = re.sub(r'[\\/:*?"<>|]', '_', title.strip())
    filename = f"StoryBoard_{safe_title}_{timestamp}.md"
    out_path = Path(output_dir) / filename

    header = f"""---
title: 「{title}」分镜脚本
source: {title}
generated_by: Story Board Skill
generated_at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
frame_duration: 15s
---

"""
    out_path.write_text(header + content.strip(), encoding="utf-8")
    return str(out_path.resolve())


def main():
    parser = argparse.ArgumentParser(description="Story Board - script to storyboard")
    parser.add_argument("--script", required=True, help="剧本文件路径 (.md)")
    parser.add_argument("--output-dir", default=".",
                        help="输出目录（默认当前目录）")
    parser.add_argument("--title", default="",
                        help="替代标题（可选）")
    args = parser.parse_args()

    # Validate API
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY")
    if not deepseek_key:
        print("ERROR: DEEPSEEK_API_KEY 环境变量未设置", file=sys.stderr)
        sys.exit(1)

    deepseek_base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

    # Read script
    script_path = Path(args.script)
    if not script_path.exists():
        print(f"ERROR: 剧本文件不存在：{args.script}", file=sys.stderr)
        sys.exit(1)

    print(f"📖 读取剧本：{script_path.resolve()}")
    script_content = read_script(args.script)

    title = args.title or get_script_title(args.script)

    # Generate storyboard
    print(f"🎬 正在生成分镜脚本...")
    print(f"   来源：{title}")
    print("=" * 60)

    user_prompt = f"""分镜

你现在担任专业分镜师，我会发给你完整剧本，要求：

1. 严格每一个分镜时长固定为15秒，精准卡点拆分，剧情无缝衔接；
2. 每个分镜必须包含：分镜编号、时长标注【15s】、景别（近景/中景/全景/特写）、运镜（推拉摇移/跟拍/手持/变焦）、画面构图、人物表情动作、完整台词、环境音效、背景音乐情绪；
3. 不删减原剧本任何台词和剧情，只按15秒时间轴切分镜头；
4. 分镜节奏贴合短剧叙事，每15秒单镜有小钩子、画面有层次感；
5. 全部拆分完成后按序号依次排列，格式清晰规整。

输出格式模板（每个分镜严格按此格式）：

---

**分镜 #1**　时长：【15s】

**景别**：[近景/中景/全景/特写]
**运镜**：[推/拉/摇/移/跟拍/手持/变焦/固定]
**画面构图**：[描述画面中人物位置、背景、视觉重点]
**人物表情动作**：[角色名：表情细节、肢体动作、走位]
**台词**：
> [角色名]：（语气）台词内容
**环境音效**：[描述环境中的声音]
**背景音乐情绪**：[描述BGM风格、情绪、节奏]

---

下面是需要分析的剧本原文：

---
{script_content}
---"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    try:
        storyboard = call_api(
            api_key=deepseek_key,
            messages=messages,
            base_url=deepseek_base,
            model=deepseek_model,
            temperature=0.25,
            max_tokens=16384,
        )
    except RuntimeError as e:
        print(f"ERROR: API 调用失败：{e}", file=sys.stderr)
        sys.exit(1)

    if not storyboard:
        print("ERROR: 分镜生成结果为空", file=sys.stderr)
        sys.exit(1)

    # Save
    out_path = save_storyboard(storyboard, title, args.output_dir)
    print(f"\n✅ 分镜脚本已保存到：{out_path}")
    print(f"   总字符数：{len(storyboard)}")

    # Count frames
    frame_count = len(re.findall(r'\*\*分镜\s*#\d+', storyboard))
    if frame_count:
        print(f"   分镜数量：{frame_count}")
    else:
        # Try alternate format
        frame_count = len(re.findall(r'(?m)^\d+[\.\、\)]', storyboard))
        print(f"   分镜数量：{frame_count}")


if __name__ == "__main__":
    main()
