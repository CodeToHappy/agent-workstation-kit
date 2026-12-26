"""Operator-owned model selection. The repository never supplies an executable."""
import json
import os
import subprocess
from pathlib import Path

from .privacy import categories, clean_text
from .project import KitError, route


def dispatch(ws, cwd, prompt, paths, *, run=False):
    decision = route(ws, prompt, paths)
    if any(".git" in path.lower().replace("\\", "/").split("/") for path in paths):
        raise KitError("Repository metadata is protected.")
    tier = decision["tier"]
    variable = "WORKKIT_" + tier.upper()
    plan = {**decision, "ran": False, "configured": bool(os.getenv(variable)) and tier != "review"}
    if not run:
        return plan
    if decision["blocked"] or decision["review"] or tier == "review":
        raise KitError("Dispatch blocked by path policy. Review the change manually.")
    text = clean_text(prompt, 4096)
    try:
        argv = json.loads(os.environ.get(variable, ""))
    except ValueError as exc:
        raise KitError(f"Set {variable} to a trusted JSON argument array.") from exc
    if (not isinstance(argv, list) or not argv or not all(isinstance(x, str) and "\0" not in x for x in argv)
            or not Path(argv[0]).is_absolute() or not Path(argv[0]).is_file()
            or Path(argv[0]).suffix.lower() in (".bat", ".cmd", ".ps1")):
        raise KitError("Use an absolute executable path and separate arguments.")
    # Avoid inheriting credentials, model settings, Git overrides, and language search paths.
    allowed = {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL",
               "APPDATA", "LOCALAPPDATA", "PATHEXT", "TMPDIR"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    try:
        result = subprocess.run(argv, cwd=cwd, input=text, capture_output=True, timeout=120,
                                encoding="utf-8", env=env)
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        raise KitError("Model runner unavailable or timed out.") from exc
    if result.returncode or not result.stdout.strip() or len(result.stdout) > 65536 or categories(result.stdout):
        raise KitError("Runner failed or its response was empty, too long or potentially sensitive.")
    return {**plan, "ran": True, "output": result.stdout.strip()}
