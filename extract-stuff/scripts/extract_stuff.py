#!/usr/bin/env python3
"""
Extract Stuff - AI script element extraction skill.

Reads a screenplay/script file, calls DeepSeek API to extract
characters (full details: age, appearance, hair, clothing),
scenes (core elements only), and props (all handheld/placed items)
for use as AIGC prompt reference.

Output format: three sections with pure white background constraint.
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


SYSTEM_PROMPT = """你是一位专业的AI绘画提示词分析师与AIGC提示词工程师。你的任务是从剧本/小说文本中精准提取画面元素，生成可直接用于AI绘画（如Midjourney/Stable Diffusion/DALL·E）的提示词。

## 核心约束
1. **固定纯白色纯色背景**：所有输出提示词必须指定纯白色背景（solid white background / pure white background），不添加任何背景元素
2. **只提取文本中明确提及的内容**：严禁脑补、扩写、篡改原文未出现的信息
3. **按三大板块分类输出**：角色画面提示词、场景画面提示词、道具画面提示词
4. **角色需按单人逐条拆分**，每一条都是独立完整的描述
5. **语言风格**：精准画面描述词，适配AIGC生成逻辑，中英文双语均可

## 输出格式模板

# 《XXX》元素提取报告

## 角色画面提示词

### 角色1：XXX（年龄）

**完整画面提示词**：
[完整的中文描述，包含下面所有细节。可用逗号或空格分隔，适配AI绘画positive prompt格式]

**分段细节**：
- **年龄特征**：[精准年龄/年龄段 + 气质年龄感描述]
- **外貌特征**：[脸型、五官细节、肤色、神态、身材体态、妆容等]
- **发型细节**：[发色、发型、长度、发饰、发丝质感等]
- **服饰全套**：[形制、颜色、材质、纹样、配饰、鞋履、穿搭层次等]
- **姿态/表情**：[文本中出现的典型姿态或表情]

### 角色2：XXX（年龄）...

---

## 场景画面提示词

- **[场景名称]**：[场景描述词，仅文本中明确提及的核心元素]

---

## 道具画面提示词

- **[道具名称]**：[道具样式、材质、颜色、细节特征]
"""


def read_script(path: str) -> str:
    """Read script content from a markdown file, stripping YAML frontmatter."""
    content = Path(path).read_text(encoding="utf-8")
    # Strip YAML frontmatter (--- ... ---)
    content = re.sub(r'^---[\s\S]*?---\n*', '', content).strip()
    return content


def save_report(content: str, title: str, output_dir: str) -> str:
    """Save the extraction report to a file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = re.sub(r'[\\/:*?"<>|]', '_', title.strip())
    filename = f"{safe_title}_元素提取_{timestamp}.md"
    out_path = Path(output_dir) / filename
    header = f"""---
title: 「{title}」元素提取报告
source: {title}
generated_by: Extract Stuff Skill
generated_at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
background: pure_white
---

"""
    out_path.write_text(header + content.strip(), encoding="utf-8")
    return str(out_path.resolve())


def main():
    parser = argparse.ArgumentParser(description="Extract Stuff - script element extraction")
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

    # Try to extract title from frontmatter or filename
    title = args.title or script_path.stem
    raw = Path(args.script).read_text(encoding="utf-8")
    m = re.search(r'title:\s*[「《]?([^」》\n]+)[」》]?', raw)
    if m:
        title = m.group(1).strip()

    # If title is still just filename stem, try to find the script title
    if title == script_path.stem:
        # Search for the script title in content
        m2 = re.search(r'《([^》]+)》|「([^」]+)」', script_content[:200])
        if m2:
            title = m2.group(1) or m2.group(2)

    # Extract elements
    print("🔍 正在提取人物、场景、道具...")
    print(f"   来源：{title}")
    print("=" * 60)

    user_prompt = f"""人物，场景，道具提取提示词

请严格按照以下要求执行：

1. 首先仔细通读并深度理解输入的全部文本内容；
2. 从文本中精准提取角色、场景、道具三类画面提示词，全程固定纯白色纯色背景，不添加任何背景元素；
3. 【角色提取强制要求】需完整拆解并提取每一位角色的全套细节，包含：
   ◦ 年龄特征（精准标注年龄段/具体年龄、气质年龄感）
   ◦ 外貌特征（五官细节、脸型、肤色、神态、身材体态、面部细节、妆容细节等）
   ◦ 发型细节（发型款式、发色、发长、发饰样式、发饰位置、发丝质感、编发/盘发细节等）
   ◦ 服饰全套细节（服饰形制、款式、颜色、面料材质、纹样图案、配色渐变、配饰、鞋履、穿搭层次、服饰版型细节等）；
4. 【场景提取要求】仅提取文本中明确提及的场景核心元素，场景描述词；
5. 【道具提取要求】精准提取文本中出现的所有手持/摆放/随身道具，包含道具样式、材质、颜色、细节特征；
6. 输出格式清晰分类：分「角色画面提示词」「场景画面提示词」「道具画面提示词」三大板块，角色需按单人逐条拆分，细节完整不遗漏、不篡改、不脑补文本外信息，语言为精准画面描述词，适配AIGC生成逻辑。

下面是需要分析的剧本原文：

---
{script_content}
---"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    try:
        report = call_api(
            api_key=deepseek_key,
            messages=messages,
            base_url=deepseek_base,
            model=deepseek_model,
            temperature=0.2,
            max_tokens=8192,
        )
    except RuntimeError as e:
        print(f"ERROR: API 调用失败：{e}", file=sys.stderr)
        sys.exit(1)

    if not report:
        print("ERROR: 提取结果为空", file=sys.stderr)
        sys.exit(1)

    # Save
    out_path = save_report(report, title, args.output_dir)
    print(f"\n✅ 元素提取报告已保存到：{out_path}")
    print(f"   总字符数：{len(report)}")


if __name__ == "__main__":
    main()
