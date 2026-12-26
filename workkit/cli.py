"""Local entry point with a stable JSON contract and bilingual help."""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sqlite3
import sys
from pathlib import Path

from . import jobs
from .board import doctor, write_board
from .connect import install
from .context import checkpoint, context, handle_hook, resume
from .dispatch import dispatch
from .language import REASONS, message
from .memory import Memory
from .privacy import audit
from .project import KitError, Workspace, project_guides, route


def _parser(lang):
    def t(en, zh):
        return zh if lang == "zh-CN" else en

    def command(group, name, en, zh):
        return group.add_parser(name, help=t(en, zh), description=t(en, zh))

    class Parser(argparse.ArgumentParser):
        def format_help(self):
            text = super().format_help()
            if lang == "zh-CN":
                for old, new in [("usage:", "用法"), ("options:", "选项"),
                                 ("positional arguments:", "位置参数"),
                                 ("show this help message and exit", "显示帮助并退出")]:
                    text = text.replace(old, new)
            return text

    parser = Parser(
        prog="workkit", description=t("Local workspace for coding agents.", "管理编程助手的本地工作区和任务。"))
    parser.add_argument("--lang", choices=("en", "zh-CN"), default=lang,
                        help=t("Interface language (WORKKIT_LANG)", "界面语言，默认读取 WORKKIT_LANG"))
    parser.add_argument("--path", default=".", help=t("Project checkout", "项目工作目录"))
    subs = parser.add_subparsers(dest="command", required=True, title=t("Commands", "命令"))
    command(subs, "init", "Create local settings and private state.", "创建项目配置和本地状态库。")
    command(subs, "doctor", "Check project health and optional integrations.", "检查工作树、记忆和可选集成。")
    command(subs, "board", "Generate a private HTML snapshot.", "生成本地 HTML 看板快照。")
    connect = command(subs, "connect", "Preview project guides, skills, hooks and MCP.", "预览项目规则、技能、钩子和 MCP。")
    connect.add_argument("--apply", action="store_true", help=t("Install locally", "写入项目文件"))
    command(subs, "hook", "Handle a client event on stdin.", "从标准输入读取客户端事件。")
    command(subs, "mcp", "Serve read-only tools on stdio.", "通过标准输入输出提供只读工具。")
    hints = command(subs, "context", "Recall relevant rules and incidents.", "召回相关规则和故障案例。")
    hints.add_argument("prompt", nargs="?", default="")
    hints.add_argument("--file", default="")
    guide = command(subs, "guides", "Preview client guidance.", "预览客户端说明文件。")
    guide.add_argument("--apply", action="store_true", help=t("Write reviewed changes", "写入已核对的变更"))
    r = command(subs, "route", "Suggest a capability tier.", "按任务和路径建议处理级别。")
    r.add_argument("prompt", help=t("Task description", "任务说明"))
    r.add_argument("paths", nargs="*", help=t("Relative paths", "相对路径"))
    send = command(subs, "dispatch", "Choose a trusted model runner.", "按任务分级选择本机配置的模型程序。")
    send.add_argument("prompt", help=t("One prompt", "单条请求"))
    send.add_argument("paths", nargs="*", help=t("Relative paths", "相对路径"))
    send.add_argument("--run", action="store_true", help=t("Start the selected program", "执行选定的程序"))
    sync = command(subs, "sync", "Move reviewed encrypted notes.", "选择需要加密交接的记录。")
    modes = sync.add_subparsers(dest="action", required=True)
    export = command(modes, "export", "Preview an encrypted handoff.", "预览需要导出的记忆和任务。")
    export.add_argument("--note", action="append", default=[], help=t("Selected memory ID", "要导出的记忆标识"))
    export.add_argument("--task", default="", help=t("Include this task's notes", "包含此任务的短记录"))
    receive = command(modes, "import", "Preview a local import.", "预览导入内容。")
    receive.add_argument("--into", default="", help=t("Existing receiving task", "接收笔记的已有任务"))
    for mode in (export, receive):
        mode.add_argument("file", type=Path, help=t("External .wk file", "仓库之外的 .wk 文件"))
        mode.add_argument("--apply", metavar="PLAN", default="", help=t("Apply reviewed plan ID", "按已复核的计划标识执行"))
    group = command(subs, "task", "Manage isolated worktrees.", "管理任务和独立工作树。")
    tasks = group.add_subparsers(dest="action", required=True, title=t("Actions", "操作"))
    ls = command(tasks, "list", "List active tasks.", "列出进行中的任务。")
    ls.add_argument("--all", action="store_true", help=t("Include archives", "包含已归档任务"))
    command(tasks, "stats", "Count tasks and checks.", "统计任务和检查次数。")

    def task(name, en, zh):
        p = command(tasks, name, en, zh)
        p.add_argument("id", help=t("Task ID", "任务标识"))
        return p

    new = task("start", "Branch from the primary checkout.", "从主工作目录当前分支创建工作树。")
    new.add_argument("title", help=t("Short title", "简短标题"))
    new.add_argument("--owner", default="operator", help=t("Public alias", "公开昵称"))
    task("inspect", "Inspect commits and status.", "查看提交和状态。")
    task("handoff", "Read the latest notes.", "读取最近的交接记录。")
    for name, en, zh in (("resume", "Resume an active task.", "恢复任务和当前验证状态。"),
                         ("checkpoint", "Save a local summary.", "保存本地阶段摘要。")):
        action = command(tasks, name, en, zh)
        action.add_argument("id", nargs="?", default="")
    task("gate", "Check readiness to merge.", "检查合并条件。")
    close = task("close", "Archive a task.", "归档任务。")
    close.add_argument("--remove", action="store_true", help=t("Remove clean merged checkout", "移除已合并的干净工作树"))
    n = task("note", "Save a short local note.", "保存一条本地记录。")
    n.add_argument("kind", choices=jobs.KINDS, help=t("Note type", "事实、决策、排除项、下一步或证据"))
    n.add_argument("body", help=t("Note text", "记录正文"))
    c = task("check", "Run a trusted local check.", "在工作树运行可信的本地检查。")
    c.add_argument("argv", nargs=argparse.REMAINDER, help=t("Executable and arguments", "程序名和参数"))
    a = task("approve", "Record a local review.", "记录对当前提交的人工复核。")
    a.add_argument("oid", help=t("Full reviewed commit ID", "已复核的完整提交号"))

    group = command(subs, "memory", "Read or save project memory.", "查询或保存项目记忆。")
    mem = group.add_subparsers(dest="action", required=True, title=t("Actions", "操作"))
    q = command(mem, "search", "Look up notes.", "检索记忆。")
    q.add_argument("query", nargs="?", default="", help=t("Search text or slug", "关键词或记忆标识"))
    q.add_argument("--file", default="", help=t("Project-relative path", "项目相对路径"))
    q.add_argument("--limit", type=int, default=5, help=t("Maximum results", "最多返回条数"))
    q.add_argument("--history", action="store_true", help=t("Include retired notes", "包含已被替代的记忆"))
    g = command(mem, "get", "Read one original note.", "查看一条记忆的原文。")
    g.add_argument("slug", help=t("Note ID", "记忆标识"))
    s = command(mem, "store", "Create a note.", "新建记忆。")
    s.add_argument("slug", help=t("Note ID", "记忆标识"))
    s.add_argument("description", help=t("Summary", "摘要"))
    s.add_argument("body", help=t("Body", "正文"))
    s.add_argument("--layer", default="M5", choices=["M1", "M2", "M3", "M4", "M5"])
    s.add_argument("--supersedes", default="", help=t("Retired IDs, comma separated", "被替代的旧标识，用逗号分隔"))
    s.add_argument("--touches", default="", help=t("File patterns, comma separated", "文件匹配规则，用逗号分隔"))
    s.add_argument("--depends-on", default="", help=t("Source IDs", "依赖的记忆标识"))
    s.add_argument("--verified-at", default="", metavar="YYYY-MM-DD")
    s.add_argument("--stale-after", default="", metavar="YYYY-MM-DD")
    command(mem, "review", "Find stale notes and repeated incidents.", "查找过期结论和重复故障。")
    feedback = command(mem, "feedback", "Rate retrieved evidence.", "评价检索结果。")
    feedback.add_argument("slug")
    feedback.add_argument("rating", choices=("helpful", "unhelpful"))
    promote = command(mem, "promote", "Preview a rule from incidents.", "从故障案例提炼规则，默认预览。")
    promote.add_argument("slug")
    promote.add_argument("rule")
    promote.add_argument("--incidents", required=True)
    promote.add_argument("--exclude", default="", help=t("Negative example paths", "不应命中的示例路径"))
    promote.add_argument("--apply", metavar="PLAN", default="")
    correct = command(mem, "correct", "Preview a versioned correction.", "预览替代现行规则的新版本。")
    correct.add_argument("previous")
    correct.add_argument("slug")
    correct.add_argument("replacement")
    correct.add_argument("--apply", metavar="PLAN", default="")
    command(mem, "reindex", "Rebuild the search index.", "重建搜索索引。")
    aud = command(subs, "audit", "Inspect tracked material.", "检查已跟踪的文件和提交信息。")
    mode = aud.add_mutually_exclusive_group()
    mode.add_argument("--history", action="store_true", help=t("All ancestors of HEAD", "当前提交及所有祖先"))
    mode.add_argument("--staged", action="store_true", help=t("Entire Git index", "整个 Git 暂存区"))
    return parser


def _run(args):
    if args.command == "init":
        return {"root": str(Workspace.init(args.path, args.lang).root)}
    if args.command == "audit":
        return audit(Path(args.path), history=args.history, staged=args.staged)
    ws = Workspace(args.path)
    if args.command == "doctor":
        return doctor(ws)
    if args.command == "board":
        return {"file": str(write_board(ws, args.lang))}
    if args.command == "connect":
        return install(ws, apply=args.apply)
    if args.command == "sync":
        from .transfer import export_bundle, import_bundle
        phrase = ""
        if args.action == "import" or args.apply:
            if not sys.stdin.isatty():
                raise KitError("Run sync in an interactive terminal. Never put passphrases in arguments.")
            phrase = getpass.getpass("Transfer passphrase: ")
        if args.action == "export":
            if args.apply and getpass.getpass("Confirm passphrase: ") != phrase:
                raise KitError("Passphrases differ.")
            return export_bundle(ws, args.file, args.note, args.task, phrase, apply=args.apply)
        return import_bundle(ws, args.file, args.into, phrase, apply=args.apply)
    if args.command == "dispatch":
        return dispatch(ws, args.path, args.prompt, args.paths, run=args.run)
    if args.command == "context":
        return context(ws, args.prompt, args.file)
    if args.command == "guides":
        return project_guides(ws, args.apply)
    if args.command == "route":
        result = route(ws, args.prompt, args.paths)
        if args.lang == "zh-CN":
            result["reason"] = REASONS[result["reason"]]
        return result
    if args.command == "memory":
        memory = Memory(ws.state / "memory")
        if args.action == "search":
            return memory.search(args.query, args.limit, args.history, path=args.file)
        if args.action == "review":
            return memory.review()
        if args.action == "feedback":
            return memory.feedback(args.slug, args.rating == "helpful")
        if args.action == "promote":
            return memory.promote(args.slug, args.rule, args.incidents, apply=args.apply, exclude=args.exclude)
        if args.action == "correct":
            return memory.correct(args.previous, args.slug, args.replacement, apply=args.apply)
        if args.action == "get":
            return memory.read(args.slug)
        if args.action == "reindex":
            return {"indexed": memory.reindex()}
        return memory.store(args.slug, args.description, args.body, layer=args.layer, supersedes=args.supersedes,
                            touches=args.touches, depends_on=args.depends_on,
                            verified_at=args.verified_at, stale_after=args.stale_after)
    if args.action == "list":
        return jobs.list_tasks(ws, args.all)
    if args.action == "stats":
        return jobs.stats(ws)
    if args.action == "start":
        return jobs.start(ws, args.id, args.title, args.owner)
    if args.action == "note":
        return jobs.note(ws, args.id, args.kind, args.body)
    if args.action == "handoff":
        return jobs.handoff(ws, args.id, args.lang)
    if args.action in ("resume", "checkpoint"):
        state = resume(ws, args.path, args.id, args.lang)
        if not state:
            raise KitError("Select an active task ID or run from its checkout.")
        return checkpoint(ws, state) if args.action == "checkpoint" else state
    if args.action == "check":
        return jobs.check(ws, args.id, args.argv)
    if args.action == "approve":
        return jobs.approve(ws, args.id, args.oid)
    if args.action == "close":
        return jobs.close(ws, args.id, remove=args.remove)
    if args.action == "gate":
        return jobs.gate(ws, args.id)
    return jobs.inspect(ws, args.id)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    default = "zh-CN" if os.getenv("WORKKIT_LANG") == "zh-CN" else "en"
    # Stop at the first subcommand so flags belonging to a child program stay intact.
    prefix = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    prefix.add_argument("--lang", default=default)
    prefix.add_argument("--path")
    prefix.add_argument("rest", nargs=argparse.REMAINDER)
    language, _ = prefix.parse_known_args(argv)
    args = _parser(language.lang).parse_args(argv)
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    try:
        if args.command == "mcp":
            from .mcp import serve
            serve(Workspace(args.path), args.path, sys.stdin, sys.stdout, args.lang)
            return 0
        if args.command == "hook":
            print(json.dumps(handle_hook(args.path, sys.stdin, args.lang), ensure_ascii=False))
            return 0
        result = _run(args)
    except (KitError, OSError, sqlite3.Error, UnicodeError) as exc:
        error = str(exc) if isinstance(exc, KitError) else "Check file permissions, UTF-8 and SQLite FTS5 support."
        print(json.dumps({"error": message(error, args.lang)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.command in ("audit", "doctor") and not result["ok"]:
        return 1
    if args.command == "task":
        if args.action == "gate" and not result["ready"]:
            return 1
        if args.action == "check" and not result["accepted"]:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
