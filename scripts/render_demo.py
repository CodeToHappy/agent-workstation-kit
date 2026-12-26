#!/usr/bin/env python3
"""Render the two README replays from real demo calls. Only maintainers need Pillow."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

if __package__:
    from . import demo
else:
    import demo

WIDTH, HEIGHT = 1200, 580
INK, PANEL, LINE = "#0d1c29", "#08131e", "#284052"
WHITE, SOFT, MUTED = "#f6fafb", "#c5d5e2", "#91aabd"
MINT, BLUE, LILAC, AMBER, RED = "#54e2bf", "#82c3ff", "#c3adff", "#ffcb79", "#ff8b8b"


@dataclass(frozen=True)
class Scene:
    title: str
    command: str
    lines: list[str]
    detail: str
    color: str
    revision: str = ""


def capture(lang):
    """Keep only safe, useful fields. In particular, never export a checkout or interpreter path."""
    def text(en, zh):
        return zh if lang == "zh-CN" else en

    scenes = []
    stale = False
    audit_ok = False

    def observe(args, result):
        nonlocal stale, audit_ok
        revision = ""
        if args == ("guides", "--apply"):
            title = text("One policy, five client guides", "一份规则，五份客户端指引")
            detail = text("All five generated files match the preview.", "五份文件与预览清单一致。")
            color, output = MINT, result
        elif args == ("task", "handoff", "fruit"):
            title = text("Ada hands the task to Lin", "Ada 把任务交给 Lin")
            detail = text("The next agent can see the decision and the next step.", "接手人可以直接看到决策和下一步。")
            color, output = BLUE, result
        elif args[:2] == ("task", "check") and not stale:
            if result["accepted"]:
                color = MINT
                title = text("Both counts are now checked", "分别校验两种水果，测试通过")
                detail = "basket.py    if min(apples, pears) < 0:"
            else:
                color = RED
                title = text("A negative pear count slips through", "只检查苹果，没发现梨的数量为负")
                detail = "basket.py    if apples < 0:"
            revision = result["oid"][:9]
            output = {key: result[key] for key in ("id", "code", "accepted")}
        elif args[:2] == ("task", "gate"):
            if not result["ready"]:
                stale = True
                color = AMBER
                title = text("A new commit invalidates the check", "有了新提交，上次的检查失效")
                detail = text("Even a README edit changes the commit under review.", "即使只改了 README，待验证的提交也变了。")
            elif stale:
                color = MINT
                title = text("A fresh check clears the gate", "对新提交重测，满足合并条件")
                detail = text("The passing result now matches both the task and its base.", "通过记录与任务和基线的提交号均匹配。")
            else:
                return
            revision = result["oid"][:9]
            output = {key: result[key] for key in ("id", "ready", "reasons")}
        elif args[:2] == ("memory", "search"):
            title = text("An old ID finds the current rule", "用旧标识找到现行规则")
            detail = text("The original note is still available through memory get.", "用 memory get 仍能查阅原始记录。")
            color = LILAC
            output = {key: result[0][key] for key in ("slug", "redirect_chain", "body")}
        elif args == ("audit", "--history"):
            audit_ok = result["ok"]
            return
        elif args == ("task", "stats") and audit_ok:
            title = text("The task is archived", "任务已归档")
            detail = text("History scan passed. The temporary worktree was removed.", "历史扫描无命中，临时工作树已回收。")
            color = MINT
            output = {k: result[k] for k in ("open", "closed", "checks", "accepted")}
        else:
            return
        if isinstance(output, str):
            lines = [line for line in output.splitlines() if line]
        elif isinstance(output, list):
            lines = json.dumps(output, indent=2, ensure_ascii=False).splitlines()
        else:
            pairs = [json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) for k, v in output.items()]
            lines = ["{", *("  " + ",\n  ".join(pairs)).splitlines(), "}"]
        command = "workkit " + " ".join("python" if arg == sys.executable else arg for arg in args)
        scenes.append(Scene(title, command, lines, detail, color, revision))

    demo.run(lang, observe=observe)
    if len(scenes) != 8 or scenes[4].revision != scenes[5].revision or scenes[3].revision == scenes[4].revision:
        raise RuntimeError("The demo changed. Review the scene selection before exporting.")
    return scenes


@lru_cache(maxsize=None)
def font(kind, size):
    from PIL import ImageFont

    families = {
        "body": ("segoeui.ttf", "DejaVuSans.ttf"),
        "bold": ("seguisb.ttf", "DejaVuSans-Bold.ttf"),
        "mono": ("consola.ttf", "DejaVuSansMono.ttf"),
        "han": ("msyh.ttc", "NotoSansCJK-Regular.ttc", "PingFang.ttc"),
        "han_bold": ("msyhbd.ttc", "NotoSansCJK-Bold.ttc", "PingFang.ttc"),
    }
    override = os.environ.get("WORKKIT_FONT_" + kind.upper())
    for candidate in ([override] if override else families[kind]):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    raise RuntimeError(f"Supply a readable font file via WORKKIT_FONT_{kind.upper()}.")


def write(draw, x, y, value, size=26, color=WHITE, face="mono"):
    """Position adjacent Latin and CJK runs on the same baseline."""
    for part in re.findall(r"[ -~·]+|[^ -~·]+", value):
        family = face if part.isascii() or set(part) <= {"·", " "} else "han_bold" if face == "bold" else "han"
        current = font(family, size)
        draw.text((round(x), y), part, anchor="ls", fill=color, font=current)
        x += draw.textlength(part, font=current)
    if x > WIDTH - 36:
        raise RuntimeError("A label exceeds the available width. Check the font metrics.")
    return x


def frame(scene, number, chars, rows):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (WIDTH, HEIGHT), INK)
    pen = ImageDraw.Draw(img)
    accent = scene.color
    pen.rounded_rectangle((1, 1, WIDTH - 2, HEIGHT - 2), radius=18, outline=LINE, width=2)
    # The same fork motif appears on the architecture map.
    pen.line([(55, 33), (55, 64)], fill=MINT, width=4)
    pen.line([(55, 53), (76, 42), (76, 34)], fill=MINT, width=4)
    for x, y in ((55, 32), (76, 32), (55, 64)):
        pen.ellipse((x-6, y-6, x+6, y+6), fill=INK, outline=MINT, width=3)
    write(pen, 99, 55, "WORKKIT", 25, WHITE, "bold")
    write(pen, 232, 55, "/  orchard", 24, MUTED)
    write(pen, 792, 55, f"{number:02} / 08", 22, SOFT)
    for i in range(8):
        left = 913 + i * 31
        pen.rounded_rectangle((left, 43, left + 22, 49), 3, fill=accent if i < number else LINE)
    write(pen, 46, 121, scene.title, 39, WHITE, "bold")
    pen.rounded_rectangle((38, 151, WIDTH-38, 502), 16, fill=PANEL, outline=LINE, width=2)
    write(pen, 67, 203, "$", 29, accent)
    visible = scene.command[:chars]
    end = write(pen, 100, 203, visible, 27, WHITE)
    if chars < len(scene.command):
        pen.rectangle((end + 2, 181, end + 14, 207), fill=accent)
    pen.line((65, 224, WIDTH-65, 224), fill=LINE, width=1)
    if len(scene.lines) > 7:
        raise RuntimeError("Too many rows to display.")
    for index, line in enumerate(scene.lines[:rows]):
        y = 263 + index * 35
        match = re.fullmatch(r'(  "[^"]+": )(.+)', line)
        if match:
            x = write(pen, 72, y, match[1], 26, BLUE)
            write(pen, x, y, match[2], 26, accent if match[2] not in ("[]", "[],") else SOFT)
        else:
            write(pen, 72, y, line, 26, accent if line.startswith("#") else SOFT)
    pen.ellipse((50, 538, 62, 550), fill=accent)
    x = write(pen, 82, 552, scene.detail, 23, SOFT, "mono" if scene.detail.startswith("basket.py") else "body")
    if scene.revision:
        if x > 970:
            raise RuntimeError("Caption too long for the commit ID.")
        write(pen, 985, 552, "@" + scene.revision, 25, accent)
    return img


def export(scenes, path):
    from PIL import Image

    # A shared palette prevents flicker. Keep long holds on complete output.
    swatches = Image.new("RGB", (WIDTH, HEIGHT * len(scenes)))
    for idx, scene in enumerate(scenes):
        swatches.paste(frame(scene, idx + 1, len(scene.command), len(scene.lines)), (0, idx * HEIGHT))
    palette = swatches.quantize(colors=192, method=Image.Quantize.MEDIANCUT)
    del swatches
    frames, delays = [], []
    for n, scene in enumerate(scenes, 1):
        length, rows = len(scene.command), len(scene.lines)
        ticks = [] if n == 1 else [(round(length * i / 9), 0, 60) for i in range(1, 10)]
        if n != 1:
            ticks += [(length, i, 70) for i in range(1, rows, 2)]
        ticks.append((length, rows, 3100 if n in (1, 2, 7, 8) else 2350))
        for chars, count, delay in ticks:
            view = frame(scene, n, chars, count)
            frames.append(view.quantize(palette=palette, dither=Image.Dither.NONE))
            delays.append(delay)
    frames[0].save(path, save_all=True, append_images=frames[1:], loop=0, duration=delays,
                   disposal=1, optimize=False, palette=palette.getpalette())
    print(f"{path.name}   {len(frames)} frames   {sum(delays)/1000:g}s   {path.stat().st_size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New or empty directory for review")
    parser.add_argument("--lang", choices=("en", "zh-CN", "both"), default="both")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for lang in (("en", "zh-CN") if args.lang == "both" else (args.lang,)):
        target = args.out / ("orchard.zh-CN.gif" if lang == "zh-CN" else "orchard.gif")
        if target.exists() or target.is_symlink():
            parser.error("Choose a new output path to preserve previous captures.")
        export(capture(lang), target)
