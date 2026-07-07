#!/usr/bin/env python3
"""
generate-video-skills — 全流程编排脚本

管线顺序:
  1. creat-novel  → 小说 .md
  2. creat-script → 剧本 .md
  3. extract-stuff → 元素提取 .md
  4. story-board   → 分镜 .md
  5. create-picture → Pictures/ 参考图

每一步执行完后输出该步产物的完整路径，
失败时提示用户是否跳过/重试/终止。
"""

import argparse
import glob
import os
import subprocess
import sys
import time

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

SKILLS_DIR = os.path.join(os.path.expanduser("~"), ".openclaw", "workspace", "skills")


def _script(*parts: str) -> str:
    """Build absolute path to a script inside a skill."""
    return os.path.join(SKILLS_DIR, *parts)


def _snapshot(output_dir: str) -> set:
    """Return set of absolute paths currently in *output_dir*."""
    return set(os.path.join(output_dir, f) for f in os.listdir(output_dir) if os.path.isfile(os.path.join(output_dir, f)))


def _new_files(before: set, after: set, suffix: str = ".md") -> list:
    """Return files (with given suffix) that appeared between snapshots, newest first."""
    added = after - before
    return sorted([f for f in added if f.endswith(suffix)], key=os.path.getctime, reverse=True)


def run_step(name: str, cmd: list, output_dir: str, suffix: str = ".md"):
    """Execute one pipeline step.

    Returns ``(exit_code, stdout, new_file_path_or_None)``.
    If *interactive* is True and the step fails, the user is prompted.
    """
    print(f"\n{'─' * 60}")
    print(f"▶ 阶段 {name}")
    print(f"{'─' * 60}")
    print(f"  CMD: {' '.join(cmd)}")

    before = _snapshot(output_dir)
    start = time.time()

    # Run in current working-dir so relative outputs land in the right place
    result = subprocess.run(
        cmd,
        cwd=output_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )

    elapsed = time.time() - start
    stdout = result.stdout.strip()
    stderr = result.stderr.strip()

    # Print output
    if stdout:
        # Truncate very long output for readability
        if len(stdout) > 3000:
            print(stdout[:1500])
            print(f"  ... (省略 {len(stdout) - 3000} 字符)")
            print(stdout[-1500:])
        else:
            print(stdout)
    if stderr:
        print(f"  [stderr]: {stderr[:2000]}")

    status = "✅" if result.returncode == 0 else "❌"
    print(f"  {status} 耗时 {elapsed:.1f}s, exit={result.returncode}")

    if result.returncode != 0:
        return result.returncode, stdout, None

    # Find newly created file(s)
    after = _snapshot(output_dir)
    new = _new_files(before, after, suffix)
    out_path = new[0] if new else None

    if out_path:
        print(f"  📄 产物: {os.path.basename(out_path)}")
    else:
        print(f"  ⚠️ 未找到新的 {suffix} 文件（可能未生成）")

    return result.returncode, stdout, out_path


def confirm(prompt: str) -> bool:
    """Ask a yes/no question via stdin."""
    try:
        ans = input(f"\n{prompt} (y/n) [y]: ").strip().lower()
        return ans in ("", "y", "yes")
    except (EOFError, KeyboardInterrupt):
        print("\n⚠️ 输入中断，视为 'n'")
        return False


# ---------------------------------------------------------------------------
# main pipeline
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="generate-video-skills 全流程编排",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python generate_video_pipeline.py \\
    --title "雨夜追凶" --length "短篇" --genre "悬疑" --style "暗黑" \\
    --protagonist-name "陈默" --protagonist-goal "寻找失踪妹妹" \\
    --core-conflict "连环失踪案牵出警界黑幕"

交互模式:
  python generate_video_pipeline.py --interactive
  (将逐一询问每个参数)
        """,
    )

    # ── 小说参数 ──
    parser.add_argument("--title", default="", help="小说标题")
    parser.add_argument("--length", default="短篇", help="篇幅: 短篇/中篇/长篇")
    parser.add_argument("--genre", default="悬疑", help="题材: 言情/悬疑/玄幻/都市/校园/科幻/古风/惊悚/现实")
    parser.add_argument("--style", default="", help="风格: 甜虐/暗黑/治愈/爽文/文艺/硬核")

    parser.add_argument("--protagonist-name", default="", help="主角姓名")
    parser.add_argument("--protagonist-gender", default="男", help="主角性别")
    parser.add_argument("--protagonist-personality", default="", help="主角性格")
    parser.add_argument("--protagonist-goal", default="", help="主角核心执念/目标")

    parser.add_argument("--supporting-chars", default="", help="配角设定")
    parser.add_argument("--world-bg", default="", help="世界观背景")
    parser.add_argument("--core-conflict", default="", help="核心冲突+反转点+结局走向")

    # ── 控制参数 ──
    parser.add_argument("--output-dir", default=".", help="所有产物的输出目录")
    parser.add_argument("--interactive", action="store_true", help="交互模式，每步执行前后询问")
    parser.add_argument("--auto", action="store_true", help="全自动模式，不询问直接跑完")

    # 跳过/复用已有产物
    parser.add_argument("--skip-novel", action="store_true")
    parser.add_argument("--skip-script", action="store_true")
    parser.add_argument("--skip-extract", action="store_true")
    parser.add_argument("--skip-storyboard", action="store_true")
    parser.add_argument("--skip-picture", action="store_true")
    parser.add_argument("--novel", default="", help="使用已有小说文件，跳过步骤1")
    parser.add_argument("--script", default="", help="使用已有剧本文件，跳过步骤1-2")
    parser.add_argument("--extract", default="", help="使用已有元素提取文件，跳过步骤1-3")

    args = parser.parse_args()

    # Resolve output dir as absolute path
    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("  generate-video-skills — 影视创作全流程编排")
    print("=" * 60)
    print(f"  输出目录: {output_dir}")

    # ── 交互式参数收集 ──
    if args.interactive:
        for field in [
            ("title", "小说标题"),
            ("length", "篇幅 (短篇/中篇/长篇)"),
            ("genre", "题材 (言情/悬疑/玄幻/都市/校园/科幻/古风/惊悚/现实)"),
            ("style", "风格 (甜虐/暗黑/治愈/爽文/文艺/硬核)"),
            ("protagonist_name", "主角姓名"),
            ("protagonist_gender", "主角性别 (男/女/无)"),
            ("protagonist_personality", "主角性格"),
            ("protagonist_goal", "主角核心目标"),
            ("supporting_chars", "配角设定"),
            ("world_bg", "世界观背景"),
            ("core_conflict", "核心冲突+反转点"),
        ]:
            current = getattr(args, field, "")
            prompt = f"  {label}" + (f" [{current}]" if current else "") + ": "
            try:
                val = input(prompt).strip()
            except (EOFError, KeyboardInterrupt):
                print("\n中断。")
                sys.exit(0)
            if val:
                setattr(args, field.replace("-", "_"), val)

    # ── 参数校验 ──
    if not args.novel and not args.prototype_name:
        print("\n❌ 缺少必要参数 --protagonist-name（或使用 --novel 跳过小说生成）")
        sys.exit(1)

    # ── 初始化路径 ──
    novel_path = os.path.abspath(args.novel) if args.novel else None
    script_path = os.path.abspath(args.script) if args.script else None
    extract_path = os.path.abspath(args.extract) if args.extract else None
    storyboard_path = None

    # ══════════════════════════════════════════════════════════════════
    #  1. creat-novel
    # ══════════════════════════════════════════════════════════════════
    if not args.skip_novel and not novel_path:
        novel_cmd = [
            sys.executable,
            _script("creat-novel", "scripts", "generate_novel.py"),
            "--length", args.length,
            "--genre", args.genre,
            "--style", args.style,
            "--protagonist-name", args.protagonist_name,
            "--output-dir", output_dir,
        ]
        if args.protagonist_gender:
            novel_cmd += ["--protagonist-gender", args.protagonist_gender]
        if args.protagonist_personality:
            novel_cmd += ["--protagonist-personality", args.protagonist_personality]
        if args.protagonist_goal:
            novel_cmd += ["--protagonist-goal", args.protagonist_goal]
        if args.supporting_chars:
            novel_cmd += ["--supporting-chars", args.supporting_chars]
        if args.world_bg:
            novel_cmd += ["--world-bg", args.world_bg]
        if args.core_conflict:
            novel_cmd += ["--core-conflict", args.core_conflict]

        exit_code, _, novel_path = run_step("1/5 — 生成小说 (creat-novel)", novel_cmd, output_dir)

        if exit_code != 0 or not novel_path:
            print("\n❌ 小说生成失败。流程终止。")
            sys.exit(1)

        if not args.auto:
            if not confirm("小说已生成，是否继续生成剧本？"):
                print("⏹ 用户终止。")
                sys.exit(0)

    if novel_path:
        print(f"\n📖 小说文件: {os.path.basename(novel_path)}")
    else:
        print("❌ 未找到小说文件，流程终止")
        sys.exit(1)

    # ══════════════════════════════════════════════════════════════════
    #  2. creat-script
    # ══════════════════════════════════════════════════════════════════
    if not args.skip_script and not script_path:
        script_cmd = [
            sys.executable,
            _script("creat-script", "scripts", "generate_script.py"),
            "--novel", novel_path,
            "--output-dir", output_dir,
        ]

        exit_code, _, script_path = run_step("2/5 — 生成剧本 (creat-script)", script_cmd, output_dir)

        if exit_code != 0 or not script_path:
            print("\n❌ 剧本生成失败。流程终止。")
            sys.exit(1)

        if not args.auto:
            if not confirm("剧本已生成，是否继续提取元素？"):
                print("⏹ 用户终止。")
                sys.exit(0)

    if script_path:
        print(f"\n🎬 剧本文件: {os.path.basename(script_path)}")
    else:
        print("❌ 未找到剧本文件，流程终止")
        sys.exit(1)

    # ══════════════════════════════════════════════════════════════════
    #  3. extract-stuff
    # ══════════════════════════════════════════════════════════════════
    if not args.skip_extract and not extract_path:
        extract_cmd = [
            sys.executable,
            _script("extract-stuff", "scripts", "extract_stuff.py"),
            "--script", script_path,
            "--output-dir", output_dir,
        ]

        exit_code, _, extract_path = run_step("3/5 — 提取元素 (extract-stuff)", extract_cmd, output_dir)

        if exit_code != 0 or not extract_path:
            print("\n❌ 元素提取失败。流程终止。")
            sys.exit(1)

        if not args.auto:
            if not confirm("元素已提取，是否继续分镜处理？"):
                print("⏹ 用户终止。")
                sys.exit(0)

    if extract_path:
        print(f"\n🎨 元素提取文件: {os.path.basename(extract_path)}")
    else:
        print("❌ 未找到元素提取文件，流程终止")
        sys.exit(1)

    # ══════════════════════════════════════════════════════════════════
    #  4. story-board
    # ══════════════════════════════════════════════════════════════════
    if not args.skip_storyboard:
        storyboard_cmd = [
            sys.executable,
            _script("story-board", "scripts", "story_board.py"),
            "--script", script_path,
            "--output-dir", output_dir,
        ]

        exit_code, _, storyboard_path = run_step("4/5 — 分镜处理 (story-board)", storyboard_cmd, output_dir)

        if exit_code != 0 or not storyboard_path:
            print("\n⚠️ 分镜生成失败，但继续后续步骤。")
            storyboard_path = None

        if not args.auto and storyboard_path:
            if not confirm("分镜已完成，是否继续生成参考图？"):
                print("⏹ 用户终止。")
                sys.exit(0)

    if storyboard_path:
        print(f"\n📋 分镜文件: {os.path.basename(storyboard_path)}")

    # ══════════════════════════════════════════════════════════════════
    #  5. create-picture
    # ══════════════════════════════════════════════════════════════════
    if not args.skip_picture and extract_path:
        picture_cmd = [
            sys.executable,
            _script("create-picture", "scripts", "create_picture.py"),
            "--extract", extract_path,
            "--output-dir", output_dir,
        ]

        exit_code, _, _ = run_step("5/5 — 生成参考图 (create-picture)", picture_cmd, output_dir, suffix=".png")

        if exit_code != 0:
            print("\n⚠️ 图片生成部分失败，请查看上方日志。")

    # ══════════════════════════════════════════════════════════════════
    #  Summary
    # ══════════════════════════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("  🎉 全流程完成！")
    print("=" * 60)
    print(f"  📖 小说:       {os.path.basename(novel_path) if novel_path else '(无)'}")
    print(f"  🎬 剧本:       {os.path.basename(script_path) if script_path else '(无)'}")
    print(f"  🎨 元素提取:   {os.path.basename(extract_path) if extract_path else '(无)'}")
    print(f"  📋 分镜:       {os.path.basename(storyboard_path) if storyboard_path else '(无)'}")
    print(f"  🖼️  参考图目录: {os.path.join(output_dir, 'Pictures')}")
    print("=" * 60)


if __name__ == "__main__":
    main()
