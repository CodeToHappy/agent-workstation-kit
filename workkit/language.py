"""Human-facing messages. Stable field names and user content never get translated."""

INSTRUCTIONS_ZH = (
    "在分配的分支上工作，保留其他人的改动。",
    "交接前记录决策、已排除的方案和下一步。",
    "使用检索到的笔记前，先核对适用范围和时效。",
    "申请合并前验证当前提交，如有检查失败请说明。",
)

REASONS = {
    "denied path": "路径被禁止",
    "review path": "路径需要人工复核",
    "cross-component or architectural change": "涉及多个模块或架构变更",
    "documentation only": "仅修改文档",
    "bounded implementation": "常规开发任务",
}

LABELS = {
    "Owner": "负责人", "Base": "基线", "Fact": "事实", "Decision": "决策",
    "Rejected": "已排除", "Next": "下一步", "Evidence": "证据",
    "Last check": "最近检查", "passed": "通过", "failed": "失败", "Archived": "已归档",
}

ERRORS = {
    "Unknown or closed task. Check task list.": "任务不存在或已关闭，请运行 task list 核对。",
    "Run workkit init in the main checkout first.": "请先在主工作目录运行 workkit init。",
    "Invalid workkit.toml. Check the TOML syntax and UTF-8 encoding.": "请检查 workkit.toml 的语法和 UTF-8 编码。",
    "Invalid policy, routing, instructions or targets in workkit.toml.": "请检查 workkit.toml 的策略、路由、指令和目标。",
    "Task or directory already exists. Pick a new identifier.": "任务或目录已存在，请更换标识。",
    "Review the clean current revision and its base before recording a decision.": "请先核对当前提交、工作树和基线。",
    "The checkout contains ignored files. Preserve them before removal.": "工作树包含被忽略的文件。请先保存它们。",
    "Keep this worktree until its changes are clean and merged.": "工作树尚有变更或未合并，请先保留。",
    "Memory note not found.": "未找到这条记忆。",
    "Memory successor chain contains a cycle.": "记忆替代关系形成了循环。",
    "Memory successor is missing or ambiguous.": "记忆的替代目标缺失或不唯一。",
    "Supply a query and a limit from 1 to 50.": "请输入关键词，结果数量应在 1 到 50 之间。",
    "Supply a description and a non-empty body.": "请输入描述和非空正文。",
    "Use a short identifier with letters, digits, hyphens and underscores.": "标识请使用英文字母、数字、短横线和下划线。",
    "Potentially sensitive content. Remove identifiers, credentials and local paths.": "内容可能含敏感信息，请移除身份信息、凭据和本地路径。",
    "History requires a full clone.": "历史检查需要完整克隆。",
    "Cannot inspect the requested revision.": "无法检查指定的提交。",
    "There is no commit to audit yet.": "当前没有可审查的提交，请先提交或使用 --staged。",
    "Refusing to follow a symbolic link or a junction.": "请使用普通文件或目录，不能跟随符号链接或联接。",
    "Note already exists. Use a new ID and --supersedes.": "这条记忆已存在。请换用新标识，并用 --supersedes 指明旧版。",
    "Supersede the active version only.": "请指定当前生效版本的标识。",
    "Empty, oversized or potentially sensitive memory.": "记忆为空、过大或可能包含敏感信息。",
    "Check the memory header, length and sensitive content.": "请检查记忆摘要、层级、长度和敏感内容。",
    "Expected a relative path inside the project.": "请使用项目内的相对路径。",
    "Supply a check command and a timeout of 1 to 3600 seconds.": "请提供检查命令，超时时间应在 1 到 3600 秒之间。",
    "Cannot run Git. Check PATH and repository access.": "无法运行 Git，请检查 PATH 和仓库访问权限。",
    "Query has no searchable terms.": "查询中没有可检索的词。",
    "Check file permissions, UTF-8 and SQLite FTS5 support.": "请检查文件权限、UTF-8 编码和 SQLite FTS5 支持。",
}


def message(text, lang):
    if lang != "zh-CN":
        return text
    if text.startswith("Git "):
        return "Git 操作失败，请核对仓库、当前分支和初始提交。 " + text
    return ERRORS.get(text, "无法完成操作。 " + text)
