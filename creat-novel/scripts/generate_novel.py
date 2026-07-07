#!/usr/bin/env python3
"""
Creat Novel - AI novel generation skill script.

Two-stage pipeline:
  1. DeepSeek API → enriches user's raw idea into a complete prompt template
  2. Doubao API (Volcengine/Ark) → generates the full novel based on the template

Environment variables:
  DEEPSEEK_API_KEY     - Required. DeepSeek API key.
  DOUBAO_API_KEY       - Required. 豆包 (Volcengine/Ark) API key.
  DOUBAO_BASE_URL      - Optional. Default: https://ark.cn-beijing.volces.com/api/v3
  DOUBAO_MODEL         - Optional. Default: doubao-pro-32k
  DEEPSEEK_BASE_URL    - Optional. Default: https://api.deepseek.com
  DEEPSEEK_MODEL       - Optional. Default: deepseek-chat
"""

import os
import sys
import json
import re
import argparse
from pathlib import Path
from typing import Optional
import urllib.request
import urllib.error
import ssl

# Fix Windows console encoding for emoji/unicode output
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore


# ── API caller (no third-party deps) ──────────────────────────────────────

def call_openai_compatible_api(
    api_key: str,
    messages: list,
    base_url: str,
    model: str,
    temperature: float = 0.8,
    max_tokens: int = 8192,
    stream: bool = False,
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
        "stream": stream,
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


# ── Prompt template ──────────────────────────────────────────────────────

PROMPT_TEMPLATE = """请为我创作一篇 【{length}】 小说，题材为 【{genre}】，风格 【{style}】。

## 核心设定
- **主角姓名**: {protagonist_name}
- **主角性别**: {protagonist_gender}
- **主角性格**: {protagonist_personality}
- **核心执念/目标**: {protagonist_goal}
- **配角**: {supporting_chars}
- **世界观背景**: {world_bg}
- **核心冲突**: {core_conflict}

## 结构要求
开篇快速切入场景，前300字抓住悬念；中间推进剧情，埋下伏笔；高潮集中爆发；结尾收束留白/完整闭环。

## 细节要求
注重人物心理描写、环境氛围感塑造，对话自然真实；节奏张弛有度，避免流水账；语言贴合题材调性，逻辑严谨无漏洞。

## 输出格式
分章节、标注章节名，全文流畅连贯，无口语化废话。"""

ENRICH_SYSTEM_PROMPT = """你是一位资深小说编辑和创意写作导师。你的任务是根据用户提供的基础设定，将下面的小说创作模板补充完善。

请输出一个完善后的完整创作模板（直接输出模板内容即可，不要额外解释），保留所有结构，并：
1. 如果用户提供的信息不够具体，根据题材和风格进行合理补充和细化
2. 补充更多具体的剧情走向、关键场景、伏笔设计
3. 给出具体的写作建议（如开篇方式、氛围塑造手法）
4. 为配角增加更详细的角色弧光
5. 细化核心冲突的层次和反转点

模板内容如下："""


# ── Novel word count mapping ──────────────────────────────────────────────

LENGTH_TOKENS = {
    "短篇": 4096,
    "中篇": 8192,
    "长篇": 16384,
}


# ── Main workflow ─────────────────────────────────────────────────────────

def extract_title(rich_prompt: str) -> str:
    """Try to extract a novel title from the enriched prompt."""
    # Look for patterns like 「《xxx》」 or 「书名：xxx」
    patterns = [
        r'《([^》]+)》',
        r'小说[名称名](?:\s*[:：]\s*)([^\n]+)',
        r'书名(?:\s*[:：]\s*)([^\n]+)',
        r'标题(?:\s*[:：]\s*)([^\n]+)',
        r'#+\s*(?:《)?([^《》\n]{2,20})(?:》)?',
    ]
    for p in patterns:
        m = re.search(p, rich_prompt)
        if m:
            return m.group(1).strip()
    return "无题"


def build_novel_prompt(**kwargs) -> str:
    """Build the structured prompt template from user parameters."""
    return PROMPT_TEMPLATE.format(**kwargs)


def main():
    parser = argparse.ArgumentParser(description="Creat Novel - AI novel generation")
    parser.add_argument("--length", required=True, choices=["短篇", "中篇", "长篇"],
                        help="小说篇幅")
    parser.add_argument("--genre", required=True,
                        help="题材（言情/悬疑/玄幻/都市/校园/科幻/古风/惊悚/现实）")
    parser.add_argument("--style", required=True,
                        help="风格（甜虐/暗黑/治愈/爽文/文艺/硬核）")
    parser.add_argument("--protagonist-name", required=True, help="主角姓名")
    parser.add_argument("--protagonist-gender", default="男",
                        choices=["男", "女", "无"], help="主角性别")
    parser.add_argument("--protagonist-personality", default="", help="主角性格")
    parser.add_argument("--protagonist-goal", default="", help="核心执念/目标")
    parser.add_argument("--supporting-chars", default="", help="配角（姓名+身份+性格+作用）")
    parser.add_argument("--world-bg", default="",
                        help="世界观背景（时代/地域/特殊规则/社会环境）")
    parser.add_argument("--core-conflict", default="",
                        help="核心冲突（主要矛盾+反转点+结局走向HE/BE/开放式）")
    parser.add_argument("--output-dir", default=".",
                        help="输出目录（默认当前目录）")
    parser.add_argument("--deepseek-only", action="store_true",
                        help="仅执行DeepSeek template enrichment，不生成小说")
    args = parser.parse_args()

    # ── Validate API keys ──────────────────────────────────────────────
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY")
    if not deepseek_key:
        print("ERROR: DEEPSEEK_API_KEY 环境变量未设置", file=sys.stderr)
        sys.exit(1)

    doubao_key = os.environ.get("DOUBAO_API_KEY")
    use_deepseek_fallback = False
    if not doubao_key and not args.deepseek_only:
        print("⚠️  DOUBAO_API_KEY 未设置，自动降级使用 DeepSeek 进行第二阶段生成")
        use_deepseek_fallback = True

    # ── API endpoints ──────────────────────────────────────────────────
    deepseek_base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
    doubao_base = os.environ.get("DOUBAO_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
    doubao_model = os.environ.get("DOUBAO_MODEL", "doubao-pro-32k")

    # ── Step 1: Build prompt & enrich via DeepSeek ────────────────────
    print("=" * 60)
    print("📝 Step 1/2: DeepSeek 正在完善创作模板...")
    print("=" * 60)

    base_prompt = build_novel_prompt(
        length=args.length,
        genre=args.genre,
        style=args.style,
        protagonist_name=args.protagonist_name,
        protagonist_gender=args.protagonist_gender,
        protagonist_personality=args.protagonist_personality or "待补充",
        protagonist_goal=args.protagonist_goal or "待补充",
        supporting_chars=args.supporting_chars or "待补充",
        world_bg=args.world_bg or "待补充",
        core_conflict=args.core_conflict or "待补充（含HE/BE/开放式）",
    )

    enrich_messages = [
        {"role": "system", "content": ENRICH_SYSTEM_PROMPT},
        {"role": "user", "content": base_prompt},
    ]

    try:
        rich_prompt = call_openai_compatible_api(
            api_key=deepseek_key,
            messages=enrich_messages,
            base_url=deepseek_base,
            model=deepseek_model,
            temperature=0.7,
            max_tokens=4096,
        )
    except RuntimeError as e:
        print(f"ERROR: DeepSeek API 调用失败：{e}", file=sys.stderr)
        sys.exit(1)

    if not rich_prompt:
        print("ERROR: DeepSeek 返回为空", file=sys.stderr)
        sys.exit(1)

    print("✅ DeepSeek 模板完善完成！")
    print("-" * 60)

    # Extract title
    title = extract_title(rich_prompt)
    print(f"📖 检测到小说标题：{title}")

    if args.deepseek_only:
        print("\n[--deepseek-only] 已跳过豆包生成阶段。完善后的模板如下：\n")
        print(rich_prompt)
        # Still save the enriched template
        out_path = Path(args.output_dir) / f"{title}_模板.md"
        out_path.write_text(rich_prompt, encoding="utf-8")
        print(f"\n✅ 模板已保存到：{out_path.resolve()}")
        return

    # ── Step 2: Generate novel via Doubao ─────────────────────────────
    print("=" * 60)
    print("📖 Step 2/2: 豆包正在生成小说...")
    print("=" * 60)

    max_tokens = LENGTH_TOKENS.get(args.length, 8192)

    gen_messages = [
        {"role": "system", "content": "你是一位才华横溢的华语小说家。请根据用户提供的创作模板，写出一篇完整、高质量的小说。注意分章节，标注章节名，语言优美流畅，情节引人入胜。"},
        {"role": "user", "content": rich_prompt},
    ]

    def _generate_with_deepseek():
        return call_openai_compatible_api(
            api_key=deepseek_key,
            messages=gen_messages,
            base_url=deepseek_base,
            model=deepseek_model,
            temperature=0.85,
            max_tokens=max_tokens,
        )

    if use_deepseek_fallback:
        try:
            novel = _generate_with_deepseek()
        except RuntimeError as e:
            print(f"ERROR: DeepSeek 生成失败：{e}", file=sys.stderr)
            sys.exit(1)
    else:
        try:
            novel = call_openai_compatible_api(
                api_key=doubao_key,
                messages=gen_messages,
                base_url=doubao_base,
                model=doubao_model,
                temperature=0.85,
                max_tokens=max_tokens,
            )
        except RuntimeError as e:
            print(f"ERROR: 豆包 API 调用失败：{e}", file=sys.stderr)
            # Fallback: try with deepseek
            print("⚠️ 尝试使用 DeepSeek 作为备选生成模型...", file=sys.stderr)
        try:
            novel = call_openai_compatible_api(
                api_key=deepseek_key,
                messages=gen_messages,
                base_url=deepseek_base,
                model=deepseek_model,
                temperature=0.85,
                max_tokens=max_tokens,
            )
        except RuntimeError as e2:
            print(f"ERROR: 备选生成也失败：{e2}", file=sys.stderr)
            sys.exit(1)

    if not novel:
        print("ERROR: 生成结果为空", file=sys.stderr)
        sys.exit(1)

    # ── Save novel ────────────────────────────────────────────────────
    safe_title = re.sub(r'[\\/:*?"<>|]', '_', title)
    out_path = Path(args.output_dir) / f"{safe_title}.md"

    # Build full markdown with metadata header
    metadata = f"""---
title: 「{title}」
length: {args.length}
genre: {args.genre}
style: {args.style}
protagonist: {args.protagonist_name}
generated_by: Creat Novel Skill (DeepSeek → 豆包)
---

"""
    out_path.write_text(metadata + novel.strip(), encoding="utf-8")

    print(f"\n✅ 小说已保存到：{out_path.resolve()}")
    print(f"   长度：{args.length} | 题材：{args.genre} | 风格：{args.style}")
    print(f"   总字符数：{len(novel)}")


if __name__ == "__main__":
    main()
