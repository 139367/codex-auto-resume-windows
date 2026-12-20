# -*- coding: utf-8 -*-
"""桌面端自带 codex 可执行文件定位 (新增模块, Python 3.8+)。

原 paths.resolve_codex_command 只找 npm 原生包、node 入口、PATH 和 macOS
应用包。Windows 桌面端用户 (没装 CLI) 会找不到。这里补常见安装位置的
有限深度搜索, 供 paths.py 在抛 FileNotFoundError 前调用。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List, Optional


def _candidate_roots() -> List[Path]:
    home = Path.home()
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        roaming = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
        roots = [local / "Programs", local / "OpenAI", local / "Codex",
                 local / "ChatGPT", roaming / "npm",
                 home / ".vscode" / "extensions", home / ".codex"]
        for var in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(var):
                roots.append(Path(os.environ[var]))
        return roots
    if sys.platform == "darwin":
        return [Path("/Applications"), home / "Applications",
                home / ".vscode" / "extensions"]
    return [home / ".local" / "bin", Path("/usr/local/bin"), Path("/opt")]


def find_desktop_codex(max_depth: int = 4) -> Optional[str]:
    """有限深度查找 codex(.exe), 优先名字含 codex 的目录下的原生二进制。"""
    names = ("codex.exe", "codex") if sys.platform == "win32" else ("codex",)
    hits: List[Path] = []
    for root in _candidate_roots():
        if not root.exists():
            continue
        stack = [(root, 0)]
        while stack:
            current, depth = stack.pop()
            try:
                entries = list(current.iterdir())
            except OSError:
                continue
            for entry in entries:
                try:
                    if entry.is_file() and entry.name.lower() in names:
                        hits.append(entry)
                    elif entry.is_dir() and depth < max_depth:
                        # 只深入名字相关的目录, 避免全盘扫描
                        low = entry.name.lower()
                        if depth == 0 or any(k in low for k in
                                             ("codex", "openai", "chatgpt", "resources", "bin", "vendor")):
                            stack.append((entry, depth + 1))
                except OSError:
                    continue
    if not hits:
        return None
    hits.sort(key=lambda p: (0 if "codex" in str(p.parent).lower() else 1, len(str(p))))
    return str(hits[0])


NOT_FOUND_HINT = (
    "找不到 codex 可执行文件。任选其一:\n"
    "  1. 安装 Codex CLI 并加入 PATH (npm i -g @openai/codex);\n"
    "  2. 在配置文件里把 codex_bin 设为桌面端 codex.exe 的完整路径;\n"
    "  3. 设置环境变量 CODEX_BIN 为该路径。"
)
