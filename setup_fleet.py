#!/usr/bin/env python3
"""One-time setup for Fleet on this computer. Asks before every change and prints what it did.

    python setup_fleet.py            # interactive
    python setup_fleet.py --check    # only check, change nothing
    python setup_fleet.py --yes      # accept every step (for a machine you set up for yourself)

Steps:
  1. Python 3.9+                      (required; checked)
  2. git                              (required for the git transport; offers to install it if missing)
  3. git name + email                 (required to post on a git board; asks for them if missing)
  4. the skill for each AI agent found on this computer (Claude Code, Codex, Antigravity, Gemini CLI)
  5. a `fleet` command                (a small launcher in ~/.fleet/bin)
  6. a desktop shortcut "Fleet Dashboard" that runs start_fleet.py
Nothing is sent anywhere. Standard library only.
"""
from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
ARGS = set(sys.argv[1:])
CHECK, YES = "--check" in ARGS, "--yes" in ARGS
SKILL_HOMES = {  # where each agent reads user-level skills (vercel-labs/skills agent table)
    "Claude Code": (HOME / ".claude", HOME / ".claude" / "skills"),
    "Codex": (HOME / ".codex", HOME / ".agents" / "skills"),
    "Antigravity": (HOME / ".gemini" / "antigravity", HOME / ".gemini" / "config" / "skills"),
    "Gemini CLI": (HOME / ".gemini", HOME / ".gemini" / "skills"),
}
SKILL_FILES = ["SKILL.md", "fleet.py", "start_fleet.py", "references", "templates", "skillpack", "ui", "examples", "LICENSE",
               "README.md"]
done: list[str] = []
todo: list[str] = []  # what a check (or a skipped step) found still missing


def ask(q: str) -> bool:
    if CHECK:
        return False
    if YES:
        print(f"  {q} yes (--yes)")
        return True
    return input(f"  {q} [y/N] ").strip().lower() in ("y", "yes")


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def step_python() -> None:
    ok = sys.version_info >= (3, 9)
    print(f"1. Python {platform.python_version()}: {'OK' if ok else 'too old, install Python 3.9+ from python.org'}")
    if not ok:
        sys.exit(1)


def step_git() -> bool:
    if shutil.which("git"):
        print(f"2. git: OK ({run(['git', '--version']).stdout.strip()})")
        return True
    print("2. git: MISSING (needed for a git board; a shared-folder board works without it)")
    if sys.platform == "win32" and shutil.which("winget") and ask("Install git now with winget (Git.Git)?"):
        r = subprocess.run(["winget", "install", "--id", "Git.Git", "-e", "--source", "winget"])
        done.append("installed git with winget" if r.returncode == 0 else "tried to install git (failed)")
        print("   Re-open this window afterwards so the new git is on PATH.")
        if r.returncode == 0:
            return False  # installed; nothing left to do but reopen the window
    elif sys.platform == "darwin":
        print("   Install it with:  xcode-select --install   (or brew install git)")
    else:
        print("   Install it with your package manager, e.g.  sudo apt install git")
    todo.append("install git (or use a shared-folder board)")
    return False


def step_git_identity(have_git: bool) -> None:
    if not have_git:
        print("3. git name/email: skipped (no git)")
        return
    name = run(["git", "config", "--global", "user.name"]).stdout.strip()
    email = run(["git", "config", "--global", "user.email"]).stdout.strip()
    if name and email:
        print(f"3. git name/email: OK ({name})")
        return
    print("3. git name/email: not set (git refuses to commit without them)")
    if CHECK or YES or not sys.stdin.isatty():  # nobody here to type a name: say exactly what to run instead of waiting
        print('   run:  git config --global user.name "Your Name"')
        print('         git config --global user.email "you@example.com"')
        todo.append("set your git name and email (commands above)")
        return
    if not ask("Set them now?"):
        return
    name = name or input("   Your name: ").strip()
    email = email or input("   Your email (or a no-reply address): ").strip()
    if name and email:
        run(["git", "config", "--global", "user.name", name]); run(["git", "config", "--global", "user.email", email])
        done.append("set git user.name and user.email (global)")


def dir_hashes(root: Path) -> dict[str, str]:
    """Return {relative_posix_path: sha256_hex} for every file in SKILL_FILES under root."""
    out: dict[str, str] = {}
    for item in SKILL_FILES:
        p = root / item
        if p.is_file():
            out[item] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and ".git" not in f.parts:
                    out[f.relative_to(root).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def skill_mismatches(src: Path, dest: Path) -> list[str]:
    """Sorted list of relative file paths whose sha256 differs between src and dest (missing, extra, or changed)."""
    a, b = dir_hashes(src), dir_hashes(dest)
    return sorted(k for k in (a.keys() | b.keys()) if a.get(k) != b.get(k))


def step_skills() -> None:
    print("4. The Fleet skill for your AI agents:")
    found = [(a, d) for a, (home, d) in SKILL_HOMES.items() if home.exists()]
    if not found:
        print("   no supported agent found (Claude Code, Codex, Antigravity, Gemini CLI); install one and re-run")
        todo.append("install an AI agent (Claude Code, Codex, Antigravity or Gemini CLI), then re-run setup")
        return
    src_hashes = dir_hashes(HERE)
    for agent, skills_dir in found:
        dest = skills_dir / "multi-laptop-orchestrator"
        if dest.exists() and dest.resolve() == HERE:
            print(f"   {agent}: OK (this folder is the installed skill)")
            continue
        if dest.exists():
            dst_hashes = dir_hashes(dest)
            diff = sorted(k for k in (src_hashes.keys() | dst_hashes.keys()) if src_hashes.get(k) != dst_hashes.get(k))
            if not diff:
                print(f"   {agent}: OK (verified {len(src_hashes)} files by sha256 in {dest})")
                continue
            sample = ", ".join(diff[:4]) + ("…" if len(diff) > 4 else "")
            print(f"   {agent}: hash mismatch in {len(diff)} file(s) ({sample}) in {dest}")
            state = "update"
            if CHECK:
                todo.append(f"update the skill for {agent} ({len(diff)} file hash mismatch(es))")
        else:
            state = "install"
            print(f"   {agent}: install into {dest}")
            if CHECK:
                todo.append(f"install the skill for {agent}")
        if ask(f"{state.capitalize()} the skill for {agent}?"):
            if dest.exists():
                shutil.rmtree(dest)
            dest.mkdir(parents=True)
            for item in SKILL_FILES:
                src = HERE / item
                if src.is_dir():
                    shutil.copytree(src, dest / item, ignore=shutil.ignore_patterns("__pycache__", ".git"))
                elif src.exists():
                    shutil.copy2(src, dest / item)
            left = skill_mismatches(HERE, dest)
            if left:
                print(f"   WARNING: {agent} verification failed after copy ({len(left)} mismatch(es): {', '.join(left[:4])})")
                todo.append(f"re-verify the skill copy for {agent}")
            else:
                done.append(f"{'updated' if state == 'update' else 'installed'} and sha256-verified the skill for {agent} in {dest}")


def step_command() -> None:
    bindir = HOME / ".fleet" / "bin"
    launcher = bindir / ("fleet.cmd" if sys.platform == "win32" else "fleet")
    want = (f'@echo off\r\n"{sys.executable}" "{HERE / "fleet.py"}" %*\r\n' if sys.platform == "win32"
            else f'#!/bin/sh\nexec "{sys.executable}" "{HERE / "fleet.py"}" "$@"\n')
    have = launcher.read_bytes().decode("utf-8", "replace") if launcher.exists() else None  # raw: line endings matter
    state = "OK" if have == want else "outdated (points at an old Python or folder)" if have else "not installed"
    print(f"5. `fleet` command: {state} ({launcher})")
    if have != want:
        if CHECK:
            todo.append("create or update the `fleet` command")
        if not ask(f"{'Update' if have else 'Create'} the `fleet` command?"):
            return
        bindir.mkdir(parents=True, exist_ok=True)
        launcher.write_bytes(want.encode("utf-8"))
        if sys.platform != "win32":
            launcher.chmod(0o755)
        done.append(f"{'updated' if have else 'created'} the fleet command at {launcher}")
    if any(same_dir(p, bindir) for p in os.environ.get("PATH", "").split(os.pathsep)):
        return
    if CHECK:
        todo.append(f"put {bindir} on your PATH")
    if ask(f"Add {bindir} to your PATH, so `fleet` works in every new terminal?"):
        where = add_to_path(bindir)
        if where == "already":
            print("   already on your PATH for new terminals (this one started before that)")
        elif where:
            done.append(f"added {bindir} to {where} (open a new terminal to use `fleet`)")
        else:
            print(f"   could not change PATH; add this folder to it by hand: {bindir}")


def same_dir(a: str, b: Path) -> bool:  # PATH entries may be quoted, have a trailing slash, differ in case (Windows)
    norm = lambda p: os.path.normcase(os.path.normpath(str(p).strip().strip('"')))
    return bool(a.strip()) and norm(a) == norm(b)


def add_to_path(bindir: Path) -> str:
    """Append bindir to the PATH new terminals get. Returns what changed, "already" if nothing had to, "" on failure."""
    if sys.platform == "win32":
        # the user PATH only, read raw so %VAR% entries stay unexpanded and its value type is kept; the folder arrives via
        # the environment, so no quoting can break the command. Only after a real change do the two throwaway writes make
        # Windows tell open apps that PATH changed.
        ps = ("$ErrorActionPreference = 'Stop'; $b = $env:FLEET_BIN.TrimEnd('\\'); "
              "$k = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true); "
              "try { $p = [string]$k.GetValue('Path', '', 'DoNotExpandEnvironmentNames'); "
              "if (($p -split ';' | ForEach-Object { $_.Trim().Trim('\"').TrimEnd('\\') }) -contains $b) { 'already' } else { "
              "$kind = if ($k.GetValueNames() -contains 'Path') { $k.GetValueKind('Path') } else { 'ExpandString' }; "
              "$k.SetValue('Path', ((@($p.TrimEnd(';'), $b) | Where-Object { $_ }) -join ';'), $kind); "
              "[Environment]::SetEnvironmentVariable('FLEET_SETUP_TMP', '1', 'User'); "
              "[Environment]::SetEnvironmentVariable('FLEET_SETUP_TMP', $null, 'User'); 'added' } } finally { $k.Close() }")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           env={**os.environ, "FLEET_BIN": str(bindir)})
        last = r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""
        return {"added": "your user PATH", "already": "already"}.get(last, "")
    # interactive terminals read ~/.zshrc (zsh) or ~/.bashrc (bash); login shells (ssh, macOS bash) read ~/.profile
    rcs = [HOME / ".zshrc"] if os.environ.get("SHELL", "").endswith("zsh") else [HOME / ".bashrc", HOME / ".profile"]
    line = f'export PATH="$PATH:{bindir}"  # added by Fleet setup'
    changed = []
    try:
        for rc in rcs:
            if line not in (rc.read_text(encoding="utf-8") if rc.exists() else ""):
                with rc.open("a", encoding="utf-8") as f:
                    f.write(f"\n{line}\n")
                changed.append(str(rc))
    except OSError:
        return ""
    return " and ".join(changed) or "already"


def desktop() -> Path:
    if sys.platform == "win32":
        r = run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"])
        if r.returncode == 0 and r.stdout.strip():
            return Path(r.stdout.strip())  # handles OneDrive-redirected desktops
    return HOME / "Desktop"


def step_shortcut() -> None:
    desk = desktop()
    starter = HERE / "start_fleet.py"
    if sys.platform == "win32":
        target = desk / "Fleet Dashboard.lnk"
    elif sys.platform == "darwin":
        target = desk / "Fleet Dashboard.command"
    else:
        target = desk / "fleet-dashboard.desktop"
    if not desk.is_dir():  # headless Linux/WSL, or a removed Desktop: nothing to put a shortcut on
        print(f"6. Desktop shortcut: skipped (no Desktop folder); open the dashboard with: python \"{starter}\"")
        return
    if sys.platform == "win32" and target.exists():  # a shortcut to an old Python or an old copy of Fleet is not OK
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:F_LNK);"
                            "$s.TargetPath; $s.Arguments"], env={**os.environ, "F_LNK": str(target)}, capture_output=True, text=True)
        got = r.stdout.strip().splitlines()
        current = len(got) == 2 and os.path.normcase(got[0]) == os.path.normcase(sys.executable)             and os.path.normcase(got[1]) == os.path.normcase(f'"{starter}"')
    else:
        current = target.exists() and str(starter) in target.read_text(encoding="utf-8", errors="replace") \
            and sys.executable in target.read_text(encoding="utf-8", errors="replace")
    existed = target.exists()
    state = "OK" if current else "outdated (points at an old Python or folder)" if existed else "not created"
    print(f"6. Desktop shortcut: {state} ({target})")
    if current:
        return
    if CHECK:
        todo.append("create or update the Fleet Dashboard shortcut")
    if not ask(f"{'Update' if target.exists() else 'Create'} the desktop shortcut \"Fleet Dashboard\"?"):
        return
    if sys.platform == "win32":
        env = {**os.environ, "F_LNK": str(target), "F_PY": sys.executable, "F_ARGS": f'"{starter}"', "F_DIR": str(HERE)}
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:F_LNK);$s.TargetPath=$env:F_PY;"
              "$s.Arguments=$env:F_ARGS;$s.WorkingDirectory=$env:F_DIR;$s.Description='Open the Fleet dashboard';"
              "$s.IconLocation=\"$env:SystemRoot\\System32\\imageres.dll,186\";$s.Save()")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, capture_output=True, text=True)
        if r.returncode != 0:
            print("   could not create the shortcut:", r.stderr.strip()[:200]); return
    elif sys.platform == "darwin":
        target.write_text(f'#!/bin/sh\ncd "{HERE}"\nexec "{sys.executable}" "{starter}"\n', encoding="utf-8")
        target.chmod(0o755)
    else:
        target.write_text("[Desktop Entry]\nType=Application\nName=Fleet Dashboard\n"
                          f'Exec="{sys.executable}" "{starter}"\nTerminal=true\nPath={HERE}\n', encoding="utf-8")
        target.chmod(0o755)
    done.append(f"{'updated' if existed else 'created'} the desktop shortcut {target}")


def main() -> None:
    print(f"Fleet setup ({'check only' if CHECK else 'accepting every step (--yes)' if YES else 'asks before each change'})\n")
    step_python()
    have_git = step_git()
    step_git_identity(have_git)
    step_skills()
    step_command()
    step_shortcut()
    print("\nChanged on this computer:" if done else "\nNothing was changed.")
    for d in done:
        print(f"  - {d}")
    if todo:
        print("\nStill to do" + (" (run `python setup_fleet.py` to fix what it can):" if CHECK else ":"))
        for t in todo:
            print(f"  - {t}")
        return
    print("\nNext: restart your AI apps so they find the skill, then double-click 'Fleet Dashboard' on your desktop "
          "(or run: python start_fleet.py).")
    print("Then, in your project, tell your AI: \"use multi-laptop-orchestrator: <your task>, <N> machines\".")


if __name__ == "__main__":
    main()
