"""Add findpress to the Claude desktop app's settings file."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

NAME = "claude_desktop_config.json"


def config_files(env=os.environ) -> list[Path]:
    """Where the app may keep its settings.

    The packaged Windows app reads a private copy under Packages, while its
    Edit Config button can open the one in Roaming. Both are kept the same.
    """
    folders = []
    if env.get("LOCALAPPDATA"):
        local = Path(env["LOCALAPPDATA"])
        folders += sorted((local / "Packages").glob("Claude_*/LocalCache/Roaming/Claude"))
        if (local / "Claude" / NAME).exists():
            folders.append(local / "Claude")
    if env.get("APPDATA"):
        folders.append(Path(env["APPDATA"]) / "Claude")
    return [f / NAME for f in folders if f.is_dir()]


def add(path: Path, command: str) -> str:
    """Add one entry, keep everything else. The first change leaves a backup."""
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    config = json.loads(text) if text.strip() else {}
    if not isinstance(config, dict) or not isinstance(config.setdefault("mcpServers", {}), dict):
        raise ValueError("unexpected contents")
    entry = {"command": command, "args": ["mcp"]}
    if config["mcpServers"].get("findpress") == entry:
        return "already there"
    backup = path.with_name(path.name + ".before-findpress")
    if text and not backup.exists():
        shutil.copy2(path, backup)
    config["mcpServers"]["findpress"] = entry
    new = path.with_name(path.name + ".new")
    new.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(new, path)
    return "added"


def running() -> bool:
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq claude.exe", "/NH"], capture_output=True).stdout
    return b"claude.exe" in out.lower()


def main(wait: float = 180) -> int:
    try:
        import mcp  # noqa: F401
    except ImportError:
        print('Install the MCP part first: pip install "findpress[mcp] @ git+https://github.com/MinjaeKIM753/findpress"')
        return 2
    exe = Path(sys.executable).with_name("findpress.exe")
    command = str(exe) if exe.exists() else shutil.which("findpress")
    files = config_files()
    if not command or not files:
        print("Could not find " + ("the Claude app's settings folder. Open the app once, then try again." if command else "findpress.exe"))
        return 1
    if running():
        # the app can write its own settings back while it is open
        print("Quit Claude now: right-click its icon near the clock, then Quit. Waiting...", flush=True)
        end = time.monotonic() + wait
        while running():
            if time.monotonic() > end:
                print("Claude is still open, so nothing was changed.")
                return 1
            time.sleep(1)
    failed = 0
    for path in files:
        try:
            print(f"{add(path, command)}: {path}")
        except (OSError, ValueError) as e:
            failed += 1
            print(f"not changed, could not read or write it ({type(e).__name__}): {path}")
    if failed < len(files):
        print("Open Claude again and ask: where is the button for ...?")
    return 1 if failed else 0
