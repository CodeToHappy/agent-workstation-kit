"""Private, static and self-contained project health report."""
import hashlib
import os
import shutil
import sqlite3
from html import escape

from . import jobs, recall
from .connect import install
from .memory import Memory
from .privacy import categories
from .project import KitError, confined, now, replace_file


def doctor(ws):
    issues = []
    try:
        pending = len(install(ws))
    except (KitError, OSError, UnicodeError):
        issues.append("client configuration conflict")
        pending = None
    try:
        memory = Memory(ws.state / "memory").review()
    except (KitError, sqlite3.Error, OSError, UnicodeError):
        issues.append("memory unavailable")
        memory = None
    try:
        active = jobs.list_tasks(ws)
        for task in active:
            try:
                jobs.inspect(ws, task["id"])
            except KitError:
                issues.append("task checkout unavailable: " + task["id"])
    except (sqlite3.Error, OSError):
        issues.append("task database unavailable")
    enabled = bool(os.environ.get("WORKKIT_MODEL_DIR"))
    semantic = enabled and recall.encoder() is not None
    if enabled and not semantic:
        issues.append("requested semantic model unavailable")
    return {"ok": not issues, "issues": issues, "pending_files": pending,
            "cli_on_path": bool(shutil.which("workkit")), "semantic": semantic,
            "active_notes": memory["active"] if memory else None,
            "review_count": len(memory["needs_review"]) if memory else None,
            "runner_tiers": [t for t in ("quick", "standard", "deep") if os.getenv("WORKKIT_" + t.upper())]}


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f3f6f8;color:#172f41;font:16px/1.5 system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:36px 5vw 64px}header,summary,footer{display:flex;align-items:center;gap:16px}
header{background:#102337;color:white;padding:22px 30px;border-radius:14px}
header b{color:#64e7be;letter-spacing:.14em}header small{margin-left:auto;color:#c1d1df}
h1{font-size:clamp(22px,3vw,30px);margin:0;font-weight:600}h2{margin:28px 0 10px;font-size:18px}
section,details,article{background:white;border:1px solid #dae4eb;border-radius:12px}
section{display:grid;grid-template-columns:repeat(4,1fr);margin:18px 0;padding:20px 0}
section div{padding:0 24px;color:#52677a}section div+div{border-left:1px solid #dce5eb}
strong{display:block;font-size:28px;color:#122d45;font-variant-numeric:tabular-nums}
summary{cursor:pointer;padding:17px 22px;overflow-wrap:anywhere}summary:before{content:'+';font:bold 20px monospace;color:#177366}
details[open] summary:before{content:'−'}details{margin-bottom:10px}
small,footer{color:#4c657b}code,pre{font:14px/1.65 ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
pre{margin:0 22px 18px;padding:16px;background:#f4f7fa;border-radius:8px;white-space:pre-wrap}
aside{margin-left:auto;font-size:14px;background:#fff2db;color:#814701;padding:3px 12px;border-radius:16px}
aside.ok{color:#14634c;background:#d6f7eb}article{padding:8px 22px;overflow-wrap:anywhere}
article p+p{border-top:1px solid #dce5eb;padding-top:10px}footer{margin-top:30px;font-size:13px}
@media(max-width:720px){header,summary{flex-wrap:wrap;gap:8px}header small{width:100%}section{grid-template-columns:1fr 1fr;gap:16px}section div+div{border:0}aside{margin-left:0}}
"""


def report(ws, lang):
    def t(en, zh):
        return zh if lang == "zh-CN" else en

    def safe(s):
        return "[…]" if categories(s) else escape(s)

    title = t("Project overview", "项目概览")
    counts, memory = jobs.stats(ws), Memory(ws.state / "memory")
    review = memory.review()
    data = [(t("Open tasks", "进行中"), counts["open"]), (t("Archived", "已归档"), counts["closed"]),
            (t("Checks passed", "检查通过"), f"{counts['accepted']} / {counts['checks']}"),
            (t("Current notes", "生效记忆"), review["active"])]
    result = [f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Workkit · {title}</title><style>{STYLE}</style></head><body><main>
<header><b>WORKKIT</b><h1>{title}</h1><small>{now()}</small></header><section>"""]
    result.extend(f"<div>{label}<strong>{value}</strong></div>" for label, value in data)
    result.append("</section><h2>" + t("Tasks · expand for handoff", "任务 · 展开查看交接记录") + "</h2>")
    active = jobs.list_tasks(ws)
    if not active:
        result.append(t("No open tasks.", "暂无进行中的任务。"))
    for item in active:
        name = item["id"]
        try:
            gate = jobs.gate(ws, name)
            ok = gate["ready"]
            note = t("Ready", "可合并") if ok else ", ".join(gate["reasons"])
            revision = f"{gate['oid'][:9]} / {gate['base_oid'][:9]}"
        except KitError:
            ok, note, revision = False, t("Unavailable", "工作树不可用"), ""
        style = ' class="ok"' if ok else ""
        result.append(f'<details><summary><b>{safe(item["title"])}</b><code>kit/{safe(name)}</code>'
                      f'<small>{revision}</small><aside{style}>{escape(note)}</aside></summary>'
                      f'<pre>{safe(jobs.handoff(ws, name, lang))}</pre></details>')
    result.append("<h2>" + t("Notes to verify", "待复核的记忆") + "</h2><article>")
    for slug, reasons in review["needs_review"].items():
        info = memory.read(slug)
        result.append(f"<p>{safe(info['description'])} · <code>{safe(slug)}</code> "
                      f"<small>{safe(', '.join(reasons))}</small></p>")
    if not review["needs_review"]:
        result.append(t("No pending reviews.", "暂无待复核项。"))
    result.append("</article><h2>" + t("Repeated incidents", "重复故障") + "</h2><article>")
    for path, slugs in review["candidates"].items():
        result.append(f"<p><code>{safe(path)}</code> · {safe(', '.join(slugs))}</p>")
    if not review["candidates"]:
        result.append(t("No open clusters.", "暂无重复故障。"))
    result.append("</article><footer>" + t("Private snapshot · run workkit board to refresh.",
                                           "本机快照 · 重新运行 workkit board 刷新。") + "</footer></main></body></html>")
    return "\n".join(result)


def write_board(ws, lang):
    dest = confined(ws.state, "board.html")
    previous = dest.read_bytes() if dest.exists() else None

    def marker(body):
        return b"<!-- workkit " + hashlib.sha256(body).hexdigest().encode() + b" -->\n"

    if previous is not None and not previous.startswith(marker(previous.partition(b"\n")[2])):
        raise KitError("Refusing to replace a manually edited dashboard.")
    body = report(ws, lang).encode()
    replace_file(dest, marker(body) + body, previous)
    return dest
