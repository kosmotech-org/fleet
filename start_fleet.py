#!/usr/bin/env python3
"""Open the Fleet dashboard. This is what the desktop shortcut runs.

    python start_fleet.py              # the board you used last time (asks the first time)
    python start_fleet.py <folder>     # a specific project/board folder
    python start_fleet.py --demo       # the replay of a real hackathon night
    python start_fleet.py --pick       # choose a different board folder

Close this window (or press Ctrl+C) to stop the dashboard. It uses no AI tokens: it only reads the board files.
"""
from __future__ import annotations  # `Path | None` below must not crash on Python 3.9

import json
import sys
import http.client
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fleet  # noqa: E402
STATE = fleet.start_file()  # `fleet join` writes it too, so the shortcut opens the board you joined last
URL = "http://127.0.0.1:8787/"  # `fleet ui`'s default port


def already_running() -> bool:
    try:  # http.client talks to 127.0.0.1 directly; urllib would honour an HTTP_PROXY setting
        c = http.client.HTTPConnection("127.0.0.1", 8787, timeout=1)
        c.request("GET", "/api/board")
        return c.getresponse().status == 200
    except OSError:
        return False


def remembered() -> Path | None:
    try:
        p = Path(json.loads(STATE.read_text(encoding="utf-8"))["board"])
        return p if (p / "fleet.json").exists() else None
    except (OSError, ValueError, KeyError):
        return None


def remember(board: Path) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"board": str(board)}), encoding="utf-8")


def pick_folder() -> Path | None:
    """Folder picker (tkinter ships with Python); falls back to typing a path."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk(); root.withdraw(); root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title="Choose your project folder (the one that contains the fleet/ board)")
        root.destroy()
    except Exception:  # noqa: BLE001 - no display / no tk
        chosen = input("Project folder with the fleet/ board (blank = demo): ").strip()
    return Path(chosen) if chosen else None


def as_board(folder: Path) -> Path | None:
    for c in (folder / "fleet", folder):
        if (c / "fleet.json").exists():
            return c.resolve()
    return None


def main() -> None:
    args = sys.argv[1:]
    print("Fleet dashboard. Close this window or press Ctrl+C to stop it.\n")
    if "--demo" in args:
        return fleet.main(["ui", "--demo", str(HERE / "examples" / "hackathon-night")])
    board = None
    folders = [a for a in args if not a.startswith("--")]
    if folders:
        board = as_board(Path(folders[0]).expanduser())
    elif "--pick" not in args:
        board = remembered()
    while board is None:
        chosen = pick_folder()
        if chosen is None:
            print("No board chosen: showing the demo. Run `python fleet.py init` in a project to make a real board.")
            return fleet.main(["ui", "--demo", str(HERE / "examples" / "hackathon-night")])
        board = as_board(chosen)
        if board is None:
            print(f"{chosen} has no Fleet board yet. In that folder run:  python \"{HERE / 'fleet.py'}\" init")
            if input("Pick another folder? [y/N] ").strip().lower() != "y":
                return fleet.main(["ui", "--demo", str(HERE / "examples" / "hackathon-night")])
    remember(board)
    if already_running():  # a second double-click must not start a second server on the same port
        print("The Fleet dashboard is already running: opening it. (Close its window first to show another board.)")
        webbrowser.open(URL)
        return
    import os
    os.environ["FLEET_DIR"] = str(board)
    os.chdir(board.parent)
    fleet.main(["ui"])


if __name__ == "__main__":
    main()
