#!/usr/bin/env python3
"""
Create Picture - AI角色/场景/道具生图技能。

读取 Extract Stuff 技能输出的元素提取文件（.md），
根据其中的角色/场景/道具描述，调用 AI 图像生成 API（OpenAI 兼容格式），
生成图片并保存到 Pictures 文件夹。

角色使用角色设定图模板（3D 动漫次世代、Unreal Engine 5 风格），
场景使用16:9横版场景图，道具使用1:1方版道具图。

支持的 API 厂家：Agnes AI（默认）、aiuxu.com 等 OpenAI 兼容图像生成接口。
"""

import os
import sys
import json
import re
import base64
import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional
import urllib.request
import urllib.error
import ssl

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# ── API 调用 ──────────────────────────────────────────────


def call_image_api(
    api_key: str,
    prompt: str,
    base_url: str,
    model: str,
    size: str = "1024x1024",
    n: int = 1,
) -> Optional[list]:
    """Call an OpenAI-compatible image generation API and return list of image data dicts."""
    url = f"{base_url.rstrip('/')}/images/generations"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    body = json.dumps({
        "model": model,
        "prompt": prompt,
        "n": n,
        "size": size,
    }).encode("utf-8")

    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=600) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            # 兼容不同 API 返回格式
            data = result.get("data", [])
            # aiuxu.com 返回 {"code": 200, "data": [...]}
            if not data and "code" in result and "data" in result:
                data = result["data"]
            return data
    except urllib.error.HTTPError as e:
        body_err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API error {e.code}: {body_err}")
    except Exception as e:
        raise RuntimeError(f"请求失败: {e}")


# ── 文件解析 ──────────────────────────────────────────────


def read_extract_file(path: str) -> str:
    """Read the extract-stuff output file."""
    content = Path(path).read_text(encoding="utf-8")
    # Strip YAML frontmatter
    content = re.sub(r'^---[\s\S]*?---\n*', '', content).strip()
    return content


def parse_extracted_content(content: str):
    """Parse the extract-stuff output into structured data."""
    sections = {
        "title": "",
        "characters": [],
        "scenes": [],
        "props": [],
    }

    # Extract title
    m = re.search(r'#\s*《([^》]+)》', content)
    if m:
        sections["title"] = m.group(1)

    # Split by section headers
    char_section = ""
    scene_section = ""
    prop_section = ""

    parts = re.split(r'\n##\s+', content)
    for part in parts:
        if "角色画面提示词" in part[:30]:
            char_section = part
        elif "场景画面提示词" in part[:30]:
            scene_section = part
        elif "道具画面提示词" in part[:30]:
            prop_section = part

    # Parse characters
    if char_section:
        char_blocks = re.split(r'\n###\s+角色\d+[：:]\s*', char_section)
        for block in char_blocks:
            block = block.strip()
            if not block or len(block) < 20:
                continue
            char_info = {}
            name_match = re.search(r'^([^（(]+)\s*[（(](\d+[^）)]*)[）)]', block)
            if name_match:
                char_info["name"] = name_match.group(1).strip()
                char_info["age"] = name_match.group(2).strip()

            # Extract full prompt
            prompt_match = re.search(
                r'\*\*完整画面提示词\*\*[：:]\s*(.*?)(?=\n\n|\n\*\*)',
                block, re.DOTALL
            )
            if prompt_match:
                char_info["full_prompt"] = prompt_match.group(1).strip()

            # Extract details
            details = {}
            detail_items = re.findall(
                r'- \*\*([^*]+)\*\*[：:]\s*(.*?)(?=\n- \*\*|\Z)', block, re.DOTALL
            )
            for key, val in detail_items:
                details[key.strip()] = val.strip()
            char_info["details"] = details

            # Fallback: combine all details into a prompt
            if "full_prompt" not in char_info:
                detail_lines = []
                for k, v in details.items():
                    detail_lines.append(f"{k}: {v}")
                char_info["full_prompt"] = "，".join(detail_lines)

            sections["characters"].append(char_info)

    # Parse scenes
    if scene_section:
        scene_items = re.findall(
            r'- \*\*([^*]+)\*\*[：:]\s*(.*?)(?=\n- \*\*|\Z)', scene_section, re.DOTALL
        )
        for key, val in scene_items:
            sections["scenes"].append({
                "name": key.strip(),
                "description": val.strip(),
            })

    # Parse props
    if prop_section:
        prop_items = re.findall(
            r'- \*\*([^*]+)\*\*[：:]\s*(.*?)(?=\n- \*\*|\Z)', prop_section, re.DOTALL
        )
        for key, val in prop_items:
            sections["props"].append({
                "name": key.strip(),
                "description": val.strip(),
            })

    return sections


# ── 提示词构建 ──────────────────────────────────────────


def build_character_prompt(char_info: dict) -> str:
    """Build the character design sheet prompt from extract info."""
    name = char_info.get("name", "")
    age = char_info.get("age", "")
    details = char_info.get("details", {})
    full_prompt = char_info.get("full_prompt", "")

    appearance = details.get("外貌特征", "")
    hair = details.get("发型细节", "")
    clothing = details.get("服饰全套", "")
    pose = details.get("姿态/表情", "")

    prompt = f"""3D 动漫次世代角色设定图，电影级 CG 质感，超写实渲染，Unreal Engine 5 风格，PBR 物理材质，全局光照，体积光，柔和暖中性自然光，8K 超高清分辨率，真实人像皮肤（毛孔、细微纹理、自然次表面散射），肤色自然冷调瓷白但不过度完美，细腻哑光肤质，无油光无湿润感，自带通透柔光质感。9:16 竖版构图，纯白极简背景，高级角色设定板排版，左侧为大比例正面全身立绘，右侧上方为正面 / 侧面 / 背面三视图，右侧中部为一张正面脸部大特写、底下为5张小图：不同表情特写含1张侧面脸特写，左底部为手部细节展示，注意手部不能多或少手指，需要清晰分明，右底部为衣服、首饰、头发等特写。有配剑或武器工具的，展示一张完整小图。生成图片：在同一张图中生成脸部特写，角色三视图，正面，侧面，背面，同一人物，五官发型服饰完全一致，无崩坏，无变形，无扭曲，全身立绘，站姿标准，结构严谨。

角色描述：{name}，{age}。
外貌：{appearance}
发型：{hair}
服饰：{clothing}
姿态表情：{pose}

完整描述：{full_prompt}"""

    return prompt.strip()


def build_scene_prompt(scene_info: dict) -> str:
    """Build a scene image prompt."""
    name = scene_info.get("name", "")
    desc = scene_info.get("description", "")

    prompt = f"""3D 动漫次世代场景设定图，电影级 CG 质感，超写实渲染，Unreal Engine 5 风格，PBR 物理材质，全局光照，体积光，柔和暖中性自然光，8K 超高清分辨率。16:9 横版构图，纯白极简背景。

场景：{name}
描述：{desc}"""

    return prompt.strip()


def build_prop_prompt(prop_info: dict) -> str:
    """Build a prop image prompt."""
    name = prop_info.get("name", "")
    desc = prop_info.get("description", "")

    prompt = f"""3D 动漫次世代道具设定图，电影级 CG 质感，超写实渲染，Unreal Engine 5 风格，PBR 物理材质，全局光照，体积光，柔和暖中性自然光，8K 超高清分辨率。1:1 方形构图，纯白极简背景，道具居中展示，高清细节，结构严谨。

道具：{name}
描述：{desc}"""

    return prompt.strip()


# ── 图片保存 ──────────────────────────────────────────────


def save_image_from_b64(b64_data: str, filepath: str) -> str:
    """Decode and save base64 image data to file."""
    try:
        img_bytes = base64.b64decode(b64_data)
        Path(filepath).write_bytes(img_bytes)
        return str(Path(filepath).resolve())
    except Exception as e:
        raise RuntimeError(f"保存图片失败 {filepath}: {e}")


def download_image_from_url(url: str, filepath: str) -> str:
    """Download image from URL and save to file."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            img_bytes = resp.read()
            Path(filepath).write_bytes(img_bytes)
            return str(Path(filepath).resolve())
    except Exception as e:
        raise RuntimeError(f"下载图片失败 {url}: {e}")


def sanitize_filename(name: str) -> str:
    """Sanitize string for use in filenames."""
    name = re.sub(r'[\\/:*?"<>|]', '_', name)
    name = re.sub(r'\s+', '_', name)
    name = name.strip('_')
    return name[:60]


# ── 主流程 ──────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="Create Picture - 从元素提取文件生成角色/场景/道具图片"
    )
    parser.add_argument(
        "--extract", required=True,
        help="Extract Stuff 输出的元素提取文件路径 (.md)"
    )
    parser.add_argument(
        "--output-dir", default=".",
        help="Pictures 文件夹的上级目录（默认当前目录，会在其下创建 Pictures 子目录）"
    )
    parser.add_argument(
        "--char-size", default="1024x1792",
        help="角色图尺寸（默认 1024x1792，9:16 竖版）"
    )
    parser.add_argument(
        "--scene-size", default="1792x1024",
        help="场景图尺寸（默认 1792x1024，16:9 横版）"
    )
    parser.add_argument(
        "--prop-size", default="1024x1024",
        help="道具图尺寸（默认 1024x1024，1:1 方版）"
    )
    parser.add_argument("--skip-char", action="store_true", help="跳过角色生成")
    parser.add_argument("--skip-scene", action="store_true", help="跳过场景生成")
    parser.add_argument("--skip-prop", action="store_true", help="跳过道具生成")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="仅显示将生成的提示词，不实际调用 API"
    )
    args = parser.parse_args()

    # ── API 配置 ──
    # 仅使用 Agnes AI
    image_api_key = os.environ.get("AGNES_API_KEY")
    if not image_api_key:
        print(
            "ERROR: 请设置 AGNES_API_KEY 环境变量",
            file=sys.stderr,
        )
        sys.exit(1)

    image_base_url = os.environ.get("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1")
    image_model = os.environ.get("AGNES_MODEL", "agnes-image-2.1-flash")
    api_provider = "Agnes AI"

    # ── 读取元素提取文件 ──
    extract_path = Path(args.extract)
    if not extract_path.exists():
        print(f"ERROR: 元素提取文件不存在：{args.extract}", file=sys.stderr)
        sys.exit(1)

    print(f"📖 读取元素提取文件：{extract_path.resolve()}")
    raw_content = read_extract_file(args.extract)
    data = parse_extracted_content(raw_content)

    title = data.get("title", extract_path.stem)
    print(f"   项目：{title}")
    print(f"   角色：{len(data['characters'])} 个")
    print(f"   场景：{len(data['scenes'])} 个")
    print(f"   道具：{len(data['props'])} 个")
    print(f"   API：{api_provider} (模型: {image_model})")
    print("=" * 60)

    # ── 准备输出目录 ──
    pics_dir = Path(args.output_dir) / "Pictures" / sanitize_filename(title)
    pics_dir.mkdir(parents=True, exist_ok=True)
    print(f"📁 图片保存目录：{pics_dir.resolve()}\n")

    generated_files = []
    success_count = 0
    skip_count = 0
    fail_count = 0

    # ── 1) 角色 ──
    if not args.skip_char:
        for idx, char in enumerate(data["characters"], 1):
            name = char.get("name", f"角色{idx}")
            print(f"  [{idx}/{len(data['characters'])}] 🧑 角色：{name}")

            prompt = build_character_prompt(char)
            safe_name = sanitize_filename(name)

            if args.dry_run:
                print(f"     ⚡ [干运行] 提示词长度：{len(prompt)} 字")
                print(f"     提示词预览：{prompt[:200]}...\n")
                skip_count += 1
                continue

            print(f"     🎨 正在生成...", end="", flush=True)
            try:
                result_data = call_image_api(
                    api_key=image_api_key,
                    prompt=prompt,
                    base_url=image_base_url,
                    model=image_model,
                    size=args.char_size,
                )
                if not result_data:
                    print(" ❌ 无返回数据")
                    fail_count += 1
                    continue

                for img_idx, img in enumerate(result_data):
                    # 检查 b64_json 或 url 格式
                    img_data = img.get("b64_json")
                    if img_data:
                        fname = f"角色_{safe_name}_{img_idx+1}.png"
                        fpath = pics_dir / fname
                        saved = save_image_from_b64(img_data, str(fpath))
                        print(f" ✅ -> {fname}", end="")
                        generated_files.append({
                            "type": "角色", "name": name, "file": str(fpath)
                        })
                        success_count += 1
                    elif "url" in img:
                        fname = f"角色_{safe_name}_{img_idx+1}.png"
                        fpath = pics_dir / fname
                        saved = download_image_from_url(img["url"], str(fpath))
                        print(f" ✅ -> {fname}", end="")
                        generated_files.append({
                            "type": "角色", "name": name, "file": str(fpath)
                        })
                        success_count += 1
                    else:
                        # 可能返回了 status/task_id (异步模式)
                        status = img.get("status", "")
                        task_id = img.get("task_id", "")
                        if task_id:
                            print(f" ⚠️ 异步任务已提交: {task_id}", end="")
                            generated_files.append({
                                "type": "角色", "name": name,
                                "task_id": task_id, "status": status
                            })
                        else:
                            print(f" ❌ 未知返回格式: {str(img)[:100]}", end="")
                            fail_count += 1
                print()
            except Exception as e:
                print(f" ❌ 失败：{e}")
                fail_count += 1
    else:
        print("  ⏭️ 跳过角色生成")

    # ── 2) 场景 ──
    if not args.skip_scene:
        for idx, scene in enumerate(data["scenes"], 1):
            name = scene.get("name", f"场景{idx}")
            print(f"  [{idx}/{len(data['scenes'])}] 🌄 场景：{name}")

            prompt = build_scene_prompt(scene)
            safe_name = sanitize_filename(name)

            if args.dry_run:
                print(f"     ⚡ [干运行] 提示词长度：{len(prompt)} 字")
                print(f"     提示词预览：{prompt[:200]}...\n")
                skip_count += 1
                continue

            print(f"     🎨 正在生成...", end="", flush=True)
            try:
                result_data = call_image_api(
                    api_key=image_api_key,
                    prompt=prompt,
                    base_url=image_base_url,
                    model=image_model,
                    size=args.scene_size,
                )
                if not result_data:
                    print(" ❌ 无返回数据")
                    fail_count += 1
                    continue

                for img_idx, img in enumerate(result_data):
                    img_data = img.get("b64_json")
                    if img_data:
                        fname = f"场景_{safe_name}_{img_idx+1}.png"
                        fpath = pics_dir / fname
                        saved = save_image_from_b64(img_data, str(fpath))
                        print(f" ✅ -> {fname}", end="")
                        generated_files.append({
                            "type": "场景", "name": name, "file": str(fpath)
                        })
                        success_count += 1
                    elif "url" in img:
                        fname = f"场景_{safe_name}_{img_idx+1}.png"
                        fpath = pics_dir / fname
                        saved = download_image_from_url(img["url"], str(fpath))
                        print(f" ✅ -> {fname}", end="")
                        generated_files.append({
                            "type": "场景", "name": name, "file": str(fpath)
                        })
                        success_count += 1
                    else:
                        status = img.get("status", "")
                        task_id = img.get("task_id", "")
                        if task_id:
                            print(f" ⚠️ 异步任务: {task_id}", end="")
                        else:
                            print(f" ❌ 未知返回", end="")
                            fail_count += 1
                print()
            except Exception as e:
                print(f" ❌ 失败：{e}")
                fail_count += 1
    else:
        print("  ⏭️ 跳过场景生成")

    # ── 3) 道具 ──
    if not args.skip_prop:
        for idx, prop in enumerate(data["props"], 1):
            name = prop.get("name", f"道具{idx}")
            print(f"  [{idx}/{len(data['props'])}] 🔧 道具：{name}")

            prompt = build_prop_prompt(prop)
            safe_name = sanitize_filename(name)

            if args.dry_run:
                print(f"     ⚡ [干运行] 提示词长度：{len(prompt)} 字")
                print(f"     提示词预览：{prompt[:200]}...\n")
                skip_count += 1
                continue

            print(f"     🎨 正在生成...", end="", flush=True)
            try:
                result_data = call_image_api(
                    api_key=image_api_key,
                    prompt=prompt,
                    base_url=image_base_url,
                    model=image_model,
                    size=args.prop_size,
                )
                if not result_data:
                    print(" ❌ 无返回数据")
                    fail_count += 1
                    continue

                for img_idx, img in enumerate(result_data):
                    img_data = img.get("b64_json")
                    if img_data:
                        fname = f"道具_{safe_name}_{img_idx+1}.png"
                        fpath = pics_dir / fname
                        saved = save_image_from_b64(img_data, str(fpath))
                        print(f" ✅ -> {fname}", end="")
                        generated_files.append({
                            "type": "道具", "name": name, "file": str(fpath)
                        })
                        success_count += 1
                    elif "url" in img:
                        fname = f"道具_{safe_name}_{img_idx+1}.png"
                        fpath = pics_dir / fname
                        saved = download_image_from_url(img["url"], str(fpath))
                        print(f" ✅ -> {fname}", end="")
                        generated_files.append({
                            "type": "道具", "name": name, "file": str(fpath)
                        })
                        success_count += 1
                    else:
                        status = img.get("status", "")
                        task_id = img.get("task_id", "")
                        if task_id:
                            print(f" ⚠️ 异步任务: {task_id}", end="")
                        else:
                            print(f" ❌ 未知返回", end="")
                            fail_count += 1
                print()
            except Exception as e:
                print(f" ❌ 失败：{e}")
                fail_count += 1
    else:
        print("  ⏭️ 跳过道具生成")

    # ── 生成索引文件 ──
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    index_content = f"""---
title: 「{title}」AI 生成图片清单
source: {title}
generated_by: Create Picture Skill (API: {api_provider} / {image_model})
generated_at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
---

# 「{title}」AI 生成图片清单

📁 目录：`Pictures/{sanitize_filename(title)}/`

## 汇总

| 类型 | 成功 | 失败 |
|:-----|:----:|:----:|
| 角色 | {len([f for f in generated_files if f['type']=='角色'])} | {fail_count} |
| 场景 | {len([f for f in generated_files if f['type']=='场景'])} | ... |
| 道具 | {len([f for f in generated_files if f['type']=='道具'])} | ... |
| **合计** | **{success_count}** | **{fail_count}** |

## 生成文件

"""
    for gf in generated_files:
        if "file" in gf:
            rel_path = os.path.relpath(gf["file"], args.output_dir)
            extra = f" ({gf.get('note', '')})" if gf.get("note") else ""
            index_content += f"- **{gf['type']}**：{gf['name']} → `{rel_path}`{extra}\n"
        if "task_id" in gf:
            extra = f" (异步任务: {gf['task_id']})"
            index_content += f"- **{gf['type']}**：{gf['name']}{extra}\n"

    index_path = pics_dir / f"图片清单_{sanitize_filename(title)}_{timestamp}.md"
    index_path.write_text(index_content, encoding="utf-8")

    # ── 最终报告 ──
    print("\n" + "=" * 60)
    if args.dry_run:
        print(f"🏁 [干运行] 完成！共 {skip_count} 个提示词已预览，未调用 API")
        print(f"   如需实际生成，去掉 --dry-run 参数运行")
    else:
        print(f"🏁 生成完成！")
        print(f"   ✅ 成功：{success_count} 张")
        print(f"   ❌ 失败：{fail_count} 张")
        print(f"   📁 保存路径：{pics_dir.resolve()}")
        print(f"   📋 清单文件：{index_path.resolve()}")
        print(f"\n   各类型图片尺寸：")
        print(f"     角色：{args.char_size}（9:16 竖版）")
        print(f"     场景：{args.scene_size}（16:9 横版）")
        print(f"     道具：{args.prop_size}（1:1 方版）")


if __name__ == "__main__":
    main()
