#!/usr/bin/env python3
"""fleet: serverless coordination for many laptops, agents and accounts.

One file, standard library only (Python 3.9+). The board is a folder of append-only logs, one file per machine:
fleet/log/<name>.md. Nobody ever writes another machine's file, so git merges and shared-folder sync never conflict.
Transports: "git" (default: any repo all machines can push to) or "folder" (a synced folder: OneDrive, Dropbox,
Google Drive, Syncthing, a network share).

Run `python fleet.py help` for the commands.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import http.server
import json
import os
import platform
import re
import secrets
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

VERSION = "0.1.0"
TYPES = ("JOIN", "ASSIGN", "ACK", "START", "HB", "DONE", "BLOCKED", "LIMIT", "CHALLENGE", "UPDATE", "FINAL",
         "PROPOSE", "REVIEW", "VOTE", "DECIDE", "AUDIT", "NOTE", "LEAVE", "QUESTION", "ANSWER", "SKILL",
         "CLAIM", "RELEASE")
REPLIES = ("ACK", "START", "DONE", "BLOCKED", "HB", "REVIEW", "VOTE", "DECIDE", "ANSWER")  # each needs its task/proposal/question
WAKE_REPLIES = ("DONE", "BLOCKED", "ANSWER", "REVIEW", "VOTE", "DECIDE")  # ACK/START/HB don't wake the assigner
BROADCAST = ("UPDATE", "FINAL", "DECIDE", "PROPOSE", "SKILL", "CHALLENGE")  # every machine must read these; a challenge can't be buried
HERE = Path(__file__).resolve().parent
UI_DIR = HERE / "ui"
DEFAULTS = {"transport": "git", "timezone_note": "", "ack_minutes": 10, "hb_minutes": 15, "deadline": "",
            "private": False, "title": "Fleet", "quorum": 2,
            "hierarchy": "leader",   # flat: anyone assigns | leader: the leader assigns | tree: a manager assigns its reports
            "strict": False}         # strict: refuse an ASSIGN that breaks the hierarchy (otherwise just warn)
# Where each agent reads skills (from the vercel-labs/skills installer's agent table). Project-level dirs are shared
# by everything working in the same repo, so one copy there serves Claude Code AND Codex/Antigravity/Gemini.
SKILL_DIRS_PROJECT = {"claude-code": ".claude/skills", "codex": ".agents/skills", "antigravity": ".agents/skills",
                      "gemini-cli": ".agents/skills"}
SKILL_DIRS_USER = {"claude-code": "~/.claude/skills", "codex": "~/.agents/skills",
                   "antigravity": "~/.gemini/config/skills", "gemini-cli": "~/.gemini/skills"}
AGENT_HOMES = {"claude-code": "~/.claude", "codex": "~/.codex", "antigravity": "~/.gemini/antigravity", "gemini-cli": "~/.gemini"}


def detect_agent() -> str:
    """Best-effort: which coding agent runs this command, from its environment. Explicit --as / FLEET_ME always win.
    shortcut: env markers differ between agent versions; add more here as agents document them."""
    m = re.match(r"[a-z]+(?:-[a-z]+)*", os.environ.get("AI_AGENT", "").strip().lower())
    ai = m.group(0) if m else ""  # "claude-code_2-1-330_agent" -> "claude-code": an agent update must not change who you are
    if ai:
        return {"claude": "claude-code", "gemini": "gemini-cli"}.get(ai, ai)
    if os.environ.get("CLAUDECODE"):
        return "claude-code"
    if any(k in os.environ for k in ("CODEX_SANDBOX", "CODEX_THREAD_ID", "CODEX_SESSION_ID")):
        return "codex"
    if any(k.startswith("ANTIGRAVITY") for k in os.environ):
        return "antigravity"
    if os.environ.get("GEMINI_CLI"):
        return "gemini-cli"
    return ""


# ---------------------------------------------------------------- board location, config, identity

def find_board(start: Path | None = None) -> Path:
    """The fleet/ folder: $FLEET_DIR, else the nearest ./fleet going upwards."""
    if os.environ.get("FLEET_DIR"):
        return Path(os.environ["FLEET_DIR"]).expanduser().resolve()
    p = (start or Path.cwd()).resolve()
    for d in (p, *p.parents):
        if (d / "fleet" / "fleet.json").exists():
            return d / "fleet"
    sys.exit("fleet: no board found here. Run `fleet init` in your repo or shared folder, or set FLEET_DIR.")


MODES = {  # presets; any key written explicitly in fleet.json wins over the mode
    "fast": {"quorum": 1, "ack_minutes": 20, "hb_minutes": 30, "evidence_rule": False},
    "standard": {"quorum": 2, "ack_minutes": 10, "hb_minutes": 15, "evidence_rule": True},
    "rigorous": {"quorum": 3, "ack_minutes": 10, "hb_minutes": 10, "evidence_rule": True, "diversity_rule": True},
}
MODE_RANK = {"fast": 0, "standard": 1, "rigorous": 2}
PIN_KEYS = ("transport", "mode", "quorum", "evidence_rule", "diversity_rule", "hierarchy", "strict")


def resolve_cfg(raw: dict) -> dict:
    mode = raw.get("mode", "standard")
    if mode not in MODES:
        sys.exit(f"fleet: unknown mode {mode!r} in fleet.json (fast, standard, rigorous)")
    cfg = {**DEFAULTS, "evidence_rule": True, "diversity_rule": False, **MODES[mode], "mode": mode, **raw}
    if cfg["transport"] not in ("git", "folder"):
        sys.exit(f"fleet: unknown transport {cfg['transport']!r} in fleet.json")
    return cfg


def load_cfg(board: Path) -> dict:
    raw = json.loads((board / "fleet.json").read_text(encoding="utf-8"))
    return pinned_transport(board, resolve_cfg(raw))


def me_file(board: Path) -> Path:
    # outside the board so it is never committed or synced; holds every agent identity on this machine for this board
    key = re.sub(r"[^A-Za-z0-9]+", "_", str(board))[-80:]
    return Path.home() / ".fleet" / f"{key}.me"


def start_file() -> Path:  # the board start_fleet.py (the desktop shortcut) opens: the last one joined or picked
    return Path.home() / ".fleet" / "start.json"


def load_me(board: Path) -> dict:
    """{"transport": ..., "default": name, "agents": {agent: name}, "known": [...], "pin": {...}, "human": name|None}."""
    f = me_file(board)
    if not f.exists():
        return {"transport": None, "default": None, "agents": {}, "known": [], "pin": {}, "human": None}
    raw = f.read_text(encoding="utf-8").strip()
    if raw.startswith("{"):
        d = json.loads(raw)
        return {"transport": d.get("transport"), "default": d.get("default"), "agents": d.get("agents") or {},
                "known": d.get("known") or [], "pin": d.get("pin") or {}, "human": d.get("human")}
    parts = raw.split()
    return {"transport": parts[1] if len(parts) > 1 else None, "default": parts[0] if parts else None,
            "agents": {}, "known": [parts[0]] if parts else [], "pin": {}, "human": None}


def governance_drift(board: Path, cfg: dict) -> list[str]:
    """Detect silent weakening of governance settings in fleet.json since this machine joined."""
    pin = load_me(board).get("pin") or {}
    if not pin:
        return []
    weak = []
    if pin.get("mode") in MODE_RANK and MODE_RANK[cfg["mode"]] < MODE_RANK[pin["mode"]]:
        weak.append(f"mode {pin['mode']}->{cfg['mode']}")
    if isinstance(pin.get("quorum"), int) and cfg.get("quorum", 2) < pin["quorum"]:
        weak.append(f"quorum {pin['quorum']}->{cfg.get('quorum')}")
    if pin.get("evidence_rule") and not cfg.get("evidence_rule"):
        weak.append("evidence_rule turned off")
    if pin.get("diversity_rule") and not cfg.get("diversity_rule"):
        weak.append("diversity_rule turned off")
    if pin.get("strict") and not cfg.get("strict"):
        weak.append("strict turned off")
    if pin.get("hierarchy") in ("leader", "tree") and cfg.get("hierarchy") == "flat":
        weak.append(f"hierarchy {pin['hierarchy']}->flat")
    return [f"TAMPER: fleet.json governance weakened since join ({', '.join(weak)}); re-run `fleet join` if intended"] if weak else []


def witness_file(board: Path) -> Path:
    """Local constant-size prefix witness: one (lines_seen, sha256) per log file (~100 B/machine)."""
    key = re.sub(r"[^A-Za-z0-9]+", "_", str(board))[-80:]
    return Path.home() / ".fleet" / "seen" / f"{key}.json"


def check_witness(board: Path) -> list[str]:
    """Detect edits, truncations or deletions of previously seen log lines on any transport."""
    wf = witness_file(board)
    try:
        seen = json.loads(wf.read_text(encoding="utf-8")) if wf.exists() else {}
    except (OSError, ValueError):
        seen = {}
    alerts, changed = [], False
    present = set()
    for f in sorted((board / "log").glob("*.md")):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,23}", f.stem) or f.is_symlink():
            continue
        present.add(f.name)
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        prev = seen.get(f.name)
        if prev:
            pn = int(prev.get("lines", 0))
            ph = prev.get("sha256", "")
            cur_pre = hashlib.sha256("\n".join(lines[:pn]).encode("utf-8")).hexdigest()
            if len(lines) < pn or cur_pre != ph:
                alerts.append(f"TAMPER: {f.name} was edited or truncated (first {pn} lines changed)")
                continue  # keep the original witness hash so the alert persists until inspected
        full_h = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
        if not prev or prev.get("lines") != len(lines) or prev.get("sha256") != full_h:
            seen[f.name] = {"lines": len(lines), "sha256": full_h}
            changed = True
    for fname in sorted(seen):
        if fname not in present:
            alerts.append(f"TAMPER: {fname} was deleted")
    if changed:
        wf.parent.mkdir(parents=True, exist_ok=True)
        wf.write_text(json.dumps(seen, indent=2) + "\n", encoding="utf-8")
    return alerts


def whoami(board: Path) -> str:
    """FLEET_ME / --as, else the name joined by the agent running this command, else this machine's default name.
    Several agents on one laptop (Claude Code + Codex + Antigravity...) each keep their own name this way."""
    me = load_me(board)
    if os.environ.get("FLEET_ME"):  # same guard as --as: only names that joined from this machine
        name = valid_name(os.environ["FLEET_ME"])
        known = set(me["agents"].values()) | ({me["default"]} if me["default"] else set()) | set(me.get("known") or [])
        if known and name not in known:
            sys.exit(f"fleet: FLEET_ME={name} is not joined on this machine (known: {', '.join(sorted(known))}); "
                     f"run `fleet join {name}` first")
        return name
    name = me["agents"].get(detect_agent()) or me["default"]
    if not name:
        sys.exit("fleet: this agent hasn't joined. Run `fleet join <name>` (several agents on one laptop: each joins "
                 "with its own name, and uses `fleet --as <name> ...` if it isn't detected automatically).")
    return name


def pinned_transport(board: Path, cfg: dict) -> dict:
    """The transport this machine joined with is pinned in ~/.fleet (never synced): a changed fleet.json can't switch it."""
    pinned = load_me(board)["transport"]
    if pinned and pinned != cfg["transport"]:
        sys.exit(f"fleet: the board's transport changed from {pinned} to {cfg['transport']} since this machine joined. "
                 f"Refusing to continue; if that was intended, run `fleet join` again.")
    return cfg


def valid_name(name: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,23}", name):
        sys.exit("fleet: names are 1-24 chars: lowercase letters, digits, - or _ (e.g. leader, gpu-box, m2).")
    return name


# ---------------------------------------------------------------- transport

def git(board: Path, *args: str, check: bool = True, timeout: float | None = None) -> subprocess.CompletedProcess:
    # core.fsmonitor can name a program to run; never let a synced repo config trigger it
    return subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(board), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=check, timeout=timeout)


def sync_pull(board: Path, cfg: dict) -> str:
    """Pull remote changes for git boards. Returns '' on success (or folder transport), or a concise error string."""
    if cfg["transport"] != "git":
        return ""
    try:
        r = git(board, "pull", "--rebase", "--autostash", "-q", check=False, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    return "" if r.returncode == 0 else ((r.stderr or r.stdout or f"git pull exit {r.returncode}").strip().splitlines()[0][:200])


def sync_push(board: Path, cfg: dict, paths: list[Path], msg: str) -> None:
    """Commit only our own files, then push; retry on a race (other machines only touch their own files)."""
    if cfg["transport"] != "git":
        return  # folder transport: the sync client does the rest
    own = [str(p) for p in paths]
    git(board, "add", "--", *own)
    if git(board, "diff", "--cached", "--quiet", "--", *own, check=False).returncode == 0:
        return
    r = git(board, "commit", "-q", "-m", msg, "--", *own, check=False)  # only fleet's files, never other staged work
    if r.returncode != 0:
        sys.exit(f"fleet: git commit failed: {(r.stderr or r.stdout).strip()[:400]}\n"
                 "(first time on this machine/account? set: git config --global user.name ... and user.email ...)")
    for attempt in range(8):
        try:
            if git(board, "push", "-q", check=False, timeout=30).returncode == 0:
                return
            git(board, "pull", "--rebase", "--autostash", "-q", check=False, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
        time.sleep(0.05 * (attempt + 1))
    print("fleet: committed locally but push failed; it will go out with the next push. Check `git status`.",
          file=sys.stderr)


VALID_LOG_STEM = re.compile(r"[a-z0-9][a-z0-9_-]{0,23}")
CONFLICT_HINT_RX = re.compile(r"\.sync-conflict-|\s+\([^)]*\)$", re.I)


def sync_conflict_copies(board: Path) -> list[dict]:
    """Detect OneDrive/Dropbox/Syncthing conflict copies in fleet/log/ that read_messages() skips. Never auto-merges."""
    log_dir = board / "log"
    if not log_dir.is_dir():
        return []
    files = sorted(log_dir.glob("*.md"))
    valid_members = sorted({f.stem for f in files if VALID_LOG_STEM.fullmatch(f.stem) and not CONFLICT_HINT_RX.search(f.stem)},
                           key=len, reverse=True)
    out: list[dict] = []
    for f in files:
        if f.is_symlink():
            continue
        stem = f.stem
        if VALID_LOG_STEM.fullmatch(stem) and not CONFLICT_HINT_RX.search(stem):
            continue
        low = stem.lower()
        member = next((m for m in valid_members if low == m or (low.startswith(m) and low[len(m):len(m) + 1] in (" ", "(", ".", "-", "_"))), None)
        if not member:
            mm = re.match(r"^([a-z0-9][a-z0-9_-]{0,23}?)(?:\.sync-conflict|\s+\(|-[A-Z0-9]{2,})", stem)
            member = mm.group(1) if mm else (re.match(r"^([a-z0-9][a-z0-9_-]{0,23})", low).group(1) if re.match(r"^([a-z0-9][a-z0-9_-]{0,23})", low) else "member")
        try:
            nlines = sum(1 for ln in f.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip())
        except OSError:
            nlines = 0
        out.append({
            "file": f.name,
            "member": member,
            "lines": nlines,
            "text": (f"SYNC CONFLICT: {f.name} looks like a sync conflict copy of {member}.md ({nlines} line(s) skipped) "
                     f"— inspect fleet/log/{f.name} and append any missing lines to fleet/log/{member}.md, then remove the conflict file (never auto-merged)"),
        })
    return out


def sync_conflict_alerts(board: Path) -> list[str]:
    return [c["text"] for c in sync_conflict_copies(board)]


# ---------------------------------------------------------------- messages

LINE = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)) \| ([A-Z]+) \| ([^|]*) \| ([^|]*) \| ?(.*)$")


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def parse_time(s: str) -> dt.datetime:
    # normalise fractional seconds (PowerShell Get-Date -Format o emits 7 digits), UTC Z, and ±HHMM for Python 3.9+
    s = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), s)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    s = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", s)
    return dt.datetime.fromisoformat(s)


def read_messages(board: Path) -> list[dict]:
    out = []
    for f in sorted((board / "log").glob("*.md")):
        frm = f.stem
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,23}", frm) or f.is_symlink():
            continue  # only regular logs named like a valid machine; symlinks or crafted names can't inject or leak files
        for i, raw in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines()):
            m = LINE.match(raw.strip())
            if m:
                t, typ, task, to, text = m.groups()
                try:
                    parse_time(t)
                except ValueError:
                    continue  # malformed timestamp (e.g. month 13) must never crash the whole fleet
                out.append({"t": t, "from": frm, "type": typ, "task": task.strip(), "to": to.strip(),
                            "text": text.strip(), "id": f"{frm}:{i}"})
    out.sort(key=lambda m: (parse_time(m["t"]), m["id"]))
    return out


LINE_BREAKS = "\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029"
TASK_RX = re.compile(r"-|(T|P|Q|C)-\d{1,6}|C-[a-z0-9][a-z0-9_-]{0,23}-\d{1,6}|backlog:[A-Za-z0-9_.:-]{1,40}|[a-z0-9][a-z0-9_-]{0,23}")
RESOURCE_RX = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,63}")
ANSWER_RX = re.compile(r"(Q|C)-\d{1,6}|C-[a-z0-9][a-z0-9_-]{0,23}-\d{1,6}")  # what `fleet answer` can close


def valid_resource(name: str) -> str:
    if not RESOURCE_RX.fullmatch(name or "") or ".." in name:
        sys.exit(f"fleet: invalid resource {name!r} (use 1-64 chars: letters, digits, _ . : / @ -, no '..')")
    return name


def clean_field(text: str) -> str:
    """One board line = one message: strip every character splitlines() treats as a line break, and the separator."""
    return "".join(" " if c in LINE_BREAKS else "/" if c == "|" else c for c in str(text))


def post(board: Path, cfg: dict, frm: str, typ: str, task: str = "-", to: str = "-", text: str = "",
         extra_paths: list[Path] | None = None) -> dict:
    typ = typ.upper()
    if typ not in TYPES:
        sys.exit(f"fleet: unknown type {typ}. Types: {' '.join(TYPES)}")
    text = clean_field(text)
    if len(text) > 600:  # every machine pays tokens to read every line
        sys.exit(f"fleet: {len(text)} characters is too long for one board line (max 600, aim for under 300): "
                 f"put the details in fleet/results/<you>_<what>.md and post the path")
    if len(text) > 300:
        print(f"fleet: {len(text)} characters; board lines read best under 300 (details go in fleet/results/)", file=sys.stderr)
    task, to = (task or "-"), (to or "-")
    if typ in ("CLAIM", "RELEASE"):
        valid_resource(task)
    elif not TASK_RX.fullmatch(task):
        sys.exit(f"fleet: invalid task/id {task!r}")
    if to not in ("-", "leader", "human") and not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,23}", to):
        sys.exit(f"fleet: invalid recipient {to!r}")
    sync_pull(board, cfg)
    msg = {"t": now_iso(), "from": frm, "type": typ, "task": task or "-", "to": to or "-", "text": text}
    log = board / "log" / f"{frm}.md"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"{msg['t']} | {typ} | {msg['task']} | {msg['to']} | {text}\n")
    sync_push(board, cfg, [log, *(extra_paths or [])], f"[{frm}] {typ} {msg['task']}: {text[:60]}")
    return msg


def kv(text: str) -> dict:
    """key=value pairs inside a message text (values without spaces, or quoted)."""
    return {k: v.strip('"') for k, v in re.findall(r'(\w+)=("[^"]*"|\S+)', text)}


def kv_val(text: str) -> str:
    """Format a value for a key=value field: sanitise quotes and quote if it contains whitespace."""
    s = clean_field(text).replace('"', "'")
    return f'"{s}"' if (not s or any(c.isspace() for c in s)) else s


# ---------------------------------------------------------------- state (mirrored in ui/app.js for replay)

WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
RESET_RX = re.compile(r"resets?\s*(?:at\s*)?(?:(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s+)?(\d{1,2}:\d{2})", re.I)


def due_time(ref: dt.datetime, hhmm: str, day: str | None = None) -> dt.datetime | None:
    """Resolve [Day] HH:MM in ref's timezone, rolling to the next matching day (or tomorrow) when <= ref."""
    try:
        t = dt.time.fromisoformat(hhmm.zfill(5))
    except ValueError:
        return None
    if day and day[:3].lower() in WEEKDAYS:
        delta = (WEEKDAYS[day[:3].lower()] - ref.weekday()) % 7
        due = dt.datetime.combine(ref.date() + dt.timedelta(days=delta), t, ref.tzinfo)
        if due <= ref:
            due += dt.timedelta(days=7)
        return due
    due = dt.datetime.combine(ref.date(), t, ref.tzinfo)
    if due < ref:
        due += dt.timedelta(days=1)
    return due


def parse_limit_windows(text: str | None, limit_at: dt.datetime | None = None, at: dt.datetime | None = None) -> list[dict]:
    """Parse ';'-separated usage windows, pairing each % with its own '[Day] HH:MM' reset and expiry."""
    if not text:
        return []
    wins = []
    for clause in re.split(r"\s*;\s*", text):
        if not clause.strip():
            continue
        u = re.search(r"(\d{1,3})\s*%(?:\s+(?:of\b[^,.;()]*?)?)?\s*used", clause, re.I)
        l = None if u else re.search(r"(\d{1,3})\s*%\s*left", clause, re.I)
        r = RESET_RX.search(clause)
        if not (u or l or r):
            continue
        used = min(100, max(0, int(u.group(1)))) if u else (min(100, max(0, 100 - int(l.group(1)))) if l else None)
        day = DAY_NAMES[WEEKDAYS[r.group(1)[:3].lower()]] if (r and r.group(1)) else None
        hhmm = r.group(2) if r else None
        due = due_time(limit_at, hhmm, day) if (limit_at and hhmm) else None
        expired = bool(due and at and at >= due)
        wins.append({"used": used, "left": int(l.group(1)) if l else None, "day": day, "reset": hhmm,
                     "expired": expired, "clause": clause.strip()})
    return wins


def active_limit(text: str | None, limit_at: dt.datetime | None = None, at: dt.datetime | None = None) -> tuple[str | None, dict | None]:
    """Return (active_text_or_None, tightest_active_window). Drops expired windows; clears limit when all expired."""
    if not text:
        return None, None
    wins = parse_limit_windows(text, limit_at, at)
    if not wins:
        return text, None
    active = [w for w in wins if not w["expired"]]
    if not active:
        return None, None
    pct_wins = [w for w in active if w["used"] is not None]
    tight = max(pct_wins, key=lambda w: w["used"]) if pct_wins else active[0]
    if len(active) == len(wins):
        return text, tight
    return "; ".join(w["clause"] for w in active), tight


def format_limit_window(w: dict) -> str:
    pct = f"{w['left']}% left" if w.get("left") is not None else (f"{w['used']}% used" if w.get("used") is not None else "")
    rst = f"resets {w['day']} {w['reset']}" if (w.get("reset") and w.get("day")) else (f"resets {w['reset']}" if w.get("reset") else "")
    return " · ".join(x for x in (pct, rst) if x) or w.get("clause", "")


def limit_level(text: str | None, tight: dict | None = None) -> str | None:
    """Classify a LIMIT message: 'warn' (>=75% used / <=25% left / plain warning), 'ok' (healthy %), 'unknown' (not exposed)."""
    if not text:
        return None
    if tight is None:
        _, tight = active_limit(text)
    if tight and tight.get("used") is not None:
        return "warn" if tight["used"] >= 75 else "ok"
    if re.search(r"\b(not exposed|unavailable|unknown|manual|unlimited|api key|local)\b", text, re.I):
        return "unknown"
    return "warn"


def parse_claude_sessions(raw: str) -> list[dict] | None:
    """Parse `claude agents --json` output into a list of session dicts, or None if invalid."""
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if isinstance(data, dict) and isinstance(data.get("agents"), list):
        data = data["agents"]
    return [x for x in data if isinstance(x, dict)] if isinstance(data, list) else None


def probe_claude_sessions() -> list[dict] | None:
    """Best-effort probe of local Claude Code sessions via `claude agents --json`; returns None when absent/unavailable."""
    if not shutil.which("claude"):
        return None
    try:
        r = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, encoding="utf-8", timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_claude_sessions(r.stdout) if r.returncode == 0 else None


def _cwd_in_project(cwd: str | None, project: Path) -> bool:
    """True only when cwd is equal to or inside project (safe against sibling prefixes, symlinks, and Windows 8.3 paths)."""
    if not cwd:
        return False
    try:
        p = os.path.normcase(os.path.abspath(str(project.resolve())))
        c = os.path.normcase(os.path.abspath(str(Path(cwd).resolve())))
        return os.path.commonpath([p, c]) == p
    except (OSError, ValueError):
        return False


def local_sessions(board: Path) -> dict[str, dict]:
    """Per-local-agent session liveness scoped strictly to this project's cwd. When none match, returns {} (never 'dead')."""
    try:
        me = load_me(board)
    except (OSError, ValueError):
        return {}
    claude_name = (me.get("agents") or {}).get("claude-code")
    if not claude_name:
        return {}
    items = probe_claude_sessions()
    if not items:
        return {}
    in_proj = [x for x in items if _cwd_in_project(x.get("cwd"), board.parent)]
    if not in_proj:
        return {}  # no session matched this project: say nothing, never falsely claim 'dead'
    alive = [x for x in in_proj if x.get("pid") or str(x.get("status") or x.get("state") or "").lower()
             not in ("dead", "exited", "stopped", "closed")]
    if alive:
        return {claude_name: {"alive": True, "count": len(alive),
                              "status": str(alive[0].get("status") or alive[0].get("state") or "alive")}}
    return {claude_name: {"alive": False, "count": 0, "status": "dead"}}


_SESSION_CACHE: dict[str, tuple[float, dict[str, dict]]] = {}
_SESSION_CACHE_LOCK = threading.Lock()


def cached_local_sessions(board: Path, ttl: float = 60.0) -> dict[str, dict]:
    """Cache local_sessions(board) for ttl seconds so 5s UI polls and status --watch don't spawn a subprocess every tick."""
    key = str(board.resolve())
    now = time.monotonic()
    with _SESSION_CACHE_LOCK:
        hit = _SESSION_CACHE.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    data = local_sessions(board)
    with _SESSION_CACHE_LOCK:
        _SESSION_CACHE[key] = (time.monotonic(), data)
    return data


def compute_state(msgs: list[dict], cfg: dict, at: dt.datetime | None = None,
                  sessions: dict[str, dict] | None = None) -> dict:
    live = at is None
    at = at or dt.datetime.now().astimezone()
    members: dict[str, dict] = {}
    tasks: dict[str, dict] = {}
    props: dict[str, dict] = {}
    questions: dict[str, dict] = {}
    challenges: dict[str, dict] = {}
    claims: dict[str, dict] = {}
    clock_ahead: dict[str, int] = {}
    integrity_alerts: list[str] = []
    first_leader: str | None = None

    def mem(n):
        return members.setdefault(n, {"name": n, "joined": False, "first_join_at": None, "known_at": None, "info": {}, "last": None,
                                      "task": None, "status": "unknown", "limit": None, "limit_by": None, "msgs": 0})

    # a reply can sort before its target: a laptop clock running behind, or a same-second tie broken by file name.
    # It waits here and is applied the moment its task, proposal or question appears.
    waiting: dict[str, list] = {}

    def reply(m) -> bool:
        typ, task = m["type"], m["task"]
        if typ in ("ACK", "START", "DONE", "BLOCKED", "HB"):
            if task not in tasks:
                return False
            tk = tasks[task]
            if m["from"] != tk["owner"]:
                tk["history"].append({"t": m["t"], "type": typ, "by": m["from"], "text": m["text"], "ignored": True})
                integrity_alerts.append(f"{m['from']} posted {typ} on {tk['owner']}'s {task}: reassign it first")
                return True
            tk["state"] = {"ACK": "acked", "START": "running", "DONE": "done", "BLOCKED": "blocked",
                           "HB": tk["state"]}[typ]
            tk["history"].append({"t": m["t"], "type": typ, "text": m["text"]})
            if typ == "DONE":
                tk["result"] = m["text"]
        elif typ in ("REVIEW", "VOTE", "DECIDE"):
            if task not in props:
                return False
            p = props[task]
            if typ == "REVIEW":
                p["reviews"].append({"by": m["from"], "text": m["text"], "t": m["t"]})
            elif typ == "VOTE":
                p["votes"][m["from"]] = m["text"].split()[0].lower() if m["text"] else "abstain"
            else:
                if p["decision"] and not p["decision"].startswith("needs-evidence"):
                    integrity_alerts.append(f"{task}: conflicting DECIDE by {m['from']} ignored (already closed)")
                else:
                    p["decision"] = m["text"]
        elif task.startswith("C-"):  # ANSWER to a challenge
            if task not in challenges:
                return False
            challenges[task]["answers"].append({"by": m["from"], "text": m["text"], "at": m["t"]})
        elif task not in questions:  # ANSWER to a question
            return False
        else:
            questions[task]["answer"] = {"by": m["from"], "text": m["text"], "at": m["t"]}
        return True

    for idx, m in enumerate(msgs):
        t = parse_time(m["t"])
        if t > at:
            if not live:
                continue  # historical replay/cutoff: ignore messages after `at`
            # live mode: a teammate's fast clock must not hide its messages; flag large forward skew
            ahead_min = int((t - at).total_seconds() // 60)
            if ahead_min >= 2:
                clock_ahead[m["from"]] = max(clock_ahead.get(m["from"], 0), ahead_min)
        me = mem(m["from"])
        me["last"], me["msgs"] = m["t"], me["msgs"] + 1
        typ, task = m["type"], m["task"]
        if typ == "JOIN":
            info = kv(m["text"])
            if info.get("role") == "leader":
                if first_leader is None:
                    first_leader = m["from"]
                elif first_leader != m["from"]:
                    info.pop("role", None)
                    integrity_alerts.append(f"TAMPER: {m['from']} tried to claim role=leader (already held by {first_leader})")
            me["joined"], me["info"], me["left"] = True, info, False
            if me["first_join_at"] is None:
                me["first_join_at"] = m["t"]
            me["known_at"] = me["known_at"] or m["t"]
        elif typ == "LEAVE":
            me["left"], me["task"] = True, None
            for res in [r for r, c in claims.items() if c["by"] == m["from"]]:
                del claims[res]
        elif typ == "CLAIM":
            cur = claims.get(task)
            if cur and cur["by"] != m["from"]:
                integrity_alerts.append(f"claim conflict on {task}: already held by {cur['by']} ({m['from']} ignored)")
            else:
                claims[task] = {"resource": task, "by": m["from"], "at": m["t"], "note": m["text"]}
        elif typ == "RELEASE":
            cur = claims.get(task)
            if cur and cur["by"] == m["from"]:
                del claims[task]
        elif typ == "ASSIGN":
            info = kv(m["text"])
            tasks[task] = {"id": task, "owner": m["to"], "state": "assigned", "by": m["from"], "at": m["t"],
                           "ack_by": info.get("ack_by"), "title": info.get("title", m["text"]), "history": []}
            if m["to"] != m["from"]:  # invited and given work by someone else: a real member, not a sock-puppet made at vote time
                mem(m["to"])["known_at"] = mem(m["to"])["known_at"] or m["t"]
            mem(m["to"])
        elif typ in REPLIES and not reply(m):
            waiting.setdefault(task, []).append(m)
        elif typ == "LIMIT":
            if m["to"] not in ("-", "") and me["info"].get("role") == "human":
                tgt = mem(m["to"])
                tgt["limit"], tgt["limit_at"], tgt["limit_by"] = m["text"], t, m["from"]
            else:
                me["limit"], me["limit_at"], me["limit_by"] = m["text"], t, None
        elif typ == "PROPOSE":
            props[task] = {"id": task, "by": m["from"], "text": m["text"], "at": m["t"],
                           "advocate": None, "reviews": [], "votes": {}, "decision": None}
        elif typ == "NOTE" and task in props and "devil's advocate for " in m["text"].lower() and m["to"] not in ("-", ""):
            props[task]["advocate"] = m["to"]
        elif typ == "QUESTION":
            questions[task] = {"id": task, "by": m["from"], "to": m["to"], "text": m["text"], "at": m["t"], "answer": None}
        elif typ == "CHALLENGE":  # "C-n reason" from `fleet challenge`; a hand-written one without an id still counts
            cm = re.match(r"(C-\d{1,6})\b\s*", m["text"])
            cid = cm.group(1) if cm and cm.group(1) not in challenges else f"C-{m['id'].replace(':', '-')}"  # a reused id can't overwrite
            challenges[cid] = {"id": cid, "by": m["from"], "to": m["to"], "target": task, "at": m["t"], "answers": [],
                               "text": m["text"][cm.end():] if cm else m["text"]}
            task = cid  # answers wait under the challenge id
        if typ in ("ASSIGN", "PROPOSE", "QUESTION", "CHALLENGE"):
            for w in waiting.pop(task, []):
                reply(w)
        if typ in ("START", "ACK") and task.startswith(("T-", "backlog")):
            if task.startswith("backlog") or task not in tasks or tasks[task]["owner"] == m["from"]:
                me["task"] = task
        if typ in ("DONE", "BLOCKED") and me["task"] == task:
            me["task"] = None

    hb = dt.timedelta(minutes=cfg["hb_minutes"])
    alerts = []
    pending = {tk["owner"] for tk in tasks.values() if tk["state"] == "assigned"}
    leaders = {n for n, x in members.items() if x["info"].get("role") == "leader"}
    # resolve challenge parties first so mine() below knows who owns each challenge
    for c in challenges.values():
        c["party"] = c["to"] if c["to"] not in ("-", "") else \
            (tasks.get(c["target"]) or {}).get("owner") or (props.get(c["target"]) or {}).get("by") or "leader"
    view, window = {"tasks": tasks, "proposals": props, "questions": questions, "challenges": challenges}, dt.timedelta(minutes=cfg["ack_minutes"])
    silent_info: dict[str, tuple[int, str]] = {}
    for n, mb in members.items():
        if not mb["joined"] or mb.get("left") or mb["info"].get("role") == "human":
            continue
        owned, since = mine(view, n, n in leaders), parse_time(mb["last"]) if mb["last"] else None
        unread = [m for m in msgs if m["from"] != n and parse_time(m["t"]) <= at and (since is None or parse_time(m["t"]) > since)
                  and (m["to"] == n or (n in leaders and m["to"] in ("leader", "human"))
                       or re.search(rf"(?<![a-z0-9_-])@{re.escape(n)}(?![a-z0-9_-])", m["text"])
                       or (m["type"] in WAKE_REPLIES and m["task"] in owned))]
        if unread and at - parse_time(unread[0]["t"]) > window:
            mb["silent_since"] = unread[0]["t"]
            silent_info[n] = (len(unread), unread[0]["t"])

    for n, me in members.items():
        age = max(dt.timedelta(0), at - parse_time(me["last"])) if me["last"] else None
        is_human = me["info"].get("role") == "human"
        me["limit"], tight = active_limit(me["limit"], me.get("limit_at"), at)
        if not me["limit"]:
            me["limit_by"] = None
        me["limit_level"] = limit_level(me["limit"], tight)
        me["limit_summary"] = format_limit_window(tight) if (me["limit"] and tight) else None
        me["claims"] = sorted(r for r, c in claims.items() if c["by"] == n)
        if sessions and n in sessions:
            me["session"] = sessions[n]
        me.pop("limit_at", None)
        if me.get("left"):
            me["status"] = "offline"
        elif is_human:
            me["status"] = "human"
        elif not me["joined"]:
            me["status"] = "not joined"
            alerts.append(f"{n} has not posted JOIN")
        elif n in silent_info:
            me["status"] = "silent"
            cnt, since_t = silent_info[n]
            lim_txt = me["limit_summary"] or (me["limit"][:50] if me["limit"] else "")
            why = f" (it posted a usage limit: {lim_txt})" if me["limit"] and me.get("limit_level") == "warn" else ""
            sess = me.get("session")
            hint = ("session dead — restart it" if sess and not sess.get("alive")
                    else "session alive, not watching — nudge it" if sess and sess.get("alive")
                    else "is its `fleet watch --once` running? Nudge it")
            alerts.append(f"{n} hasn't reacted to {cnt} message(s) since {since_t[11:16]}{why}: {hint}")
        elif (me["task"] or n in pending) and age is not None and age > 2 * hb:
            me["status"] = "stale"
            alerts.append(f"{n}: no message for {int(age.total_seconds() // 60)} min")
        elif me["task"]:
            me["status"] = "working"
        elif n in pending:
            me["status"] = "idle"  # has an assigned task waiting for its ACK: don't nag to assign another
        else:
            me["status"] = "idle"
            alerts.append(f"{n} is idle: give it a task or a backlog item")
        if not is_human and me["limit"] and me["limit_level"] == "warn" and me["status"] != "offline":
            me["status"] += " · limit"
            alerts.append(f"{n} near usage limit: {(me['limit_summary'] or me['limit'])[:80]}")
    for n, mins_ahead in sorted(clock_ahead.items()):
        alerts.append(f"{n}: message stamped {mins_ahead} min ahead of this clock")
    alerts.extend(integrity_alerts)
    for tk in tasks.values():
        if tk["state"] == "assigned" and tk.get("ack_by"):
            try:
                assigned = parse_time(tk["at"])
                due = dt.datetime.combine(assigned.date(), dt.time.fromisoformat(tk["ack_by"].zfill(5)), assigned.tzinfo)
                if due < assigned:
                    due += dt.timedelta(days=1)
                if at > due:
                    alerts.append(f"{tk['id']} not ACKed by {tk['owner']} (due {tk['ack_by']}): escalate")
            except ValueError:
                pass
        elif tk["state"] == "blocked":
            why = tk["history"][-1]["text"] if tk["history"] else tk["title"]
            alerts.append(f"{tk['id']} blocked by {tk['owner']}: {why[:80]}")
    for p in props.values():
        eligible = {}
        late_voters = []
        prop_t = parse_time(p["at"])
        for n, v in p["votes"].items():
            if n == p["by"]:
                continue
            mm = members.get(n) or {}
            if not mm.get("joined") or not mm.get("known_at") or parse_time(mm["known_at"]) > prop_t:
                late_voters.append(n)
                continue
            eligible[n] = v
        p["eligible_votes"] = eligible
        p["late_voters"] = late_voters
        p["tally"] = {k: list(eligible.values()).count(k) for k in ("yes", "no", "abstain")}
        for lv in late_voters if not p["decision"] else []:  # only while it's open; a closed one is history
            alerts.append(f"{p['id']}: vote from {lv} excluded (joined after proposal)")
        if not p["decision"]:
            alerts.append(f"{p['id']} open by {p['by']}: {p['text'][:80]}")
        elif p["decision"].startswith("overruled"):
            alerts.append(f"{p['id']} overruled: {p['decision'][:100]}")
    for q in questions.values():
        if not q["answer"]:
            alerts.append(f"{q['id']} from {q['by']} waits for an answer from {q['to']}: {q['text'][:80]}")
    # a challenge stays open until the challenged party answers (with evidence or a change of course, when the evidence
    # rule is on) or the challenger withdraws it; the leader is a party like any other
    for c in challenges.values():
        party = c["to"] if c["to"] not in ("-", "") else \
            (tasks.get(c["target"]) or {}).get("owner") or (props.get(c["target"]) or {}).get("by") or "leader"
        parties = leaders | {"leader"} if party in ("leader", "human") else {party}
        c["party"], c["open"], c["weak"] = party, True, False
        for ans in c["answers"]:
            if ans["by"] == c["by"]:
                c["open"] = False  # withdrawn by the challenger
            elif ans["by"] in parties:
                if cfg["evidence_rule"] and not (EVIDENCE_RX.search(ans["text"]) or CHANGE_RX.search(ans["text"])):
                    c["weak"] = True
                else:
                    c["open"], c["weak"] = False, False
        if c["open"]:
            how = "answered without evidence or a change; answer again" if c["weak"] else "must answer"
            alerts.append(f"{c['id']}: {c['by']} challenges {c['target']}; {party} {how} "
                          f"(fleet answer {c['id']} \"<evidence or what changes>\"): {c['text'][:80]}")
    return {"at": at.isoformat(timespec="seconds"), "members": members, "tasks": tasks, "proposals": props,
            "questions": questions, "challenges": challenges, "claims": claims, "alerts": alerts, "config": cfg}


# ---------------------------------------------------------------- hardware (for JOIN)

def hardware() -> dict:
    info = {"os": kv_val(f"{platform.system()} {platform.release()}"), "cpus": os.cpu_count() or 0}
    try:
        if sys.platform.startswith("linux"):
            kb = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
            info["ram_gb"] = round(kb / 1048576)
        elif sys.platform == "darwin":
            info["ram_gb"] = round(int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])) / 2**30)
        elif sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("c", ctypes.c_ulonglong),
                            ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong), ("f", ctypes.c_ulonglong)]
            s = MS(); s.l = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            info["ram_gb"] = round(s.total / 2**30)
    except Exception:  # noqa: BLE001 - best effort only
        pass
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                          text=True, timeout=5).strip().splitlines()[0]
            name, memtot = [x.strip() for x in out.split(",")]
            info["gpu"] = kv_val(f"{name} {memtot}")
        except Exception:  # noqa: BLE001
            pass
    return info


# ---------------------------------------------------------------- invite text

INVITE_PUBLIC = """You are **{name}**, one machine in a team coordinated through a shared board, using the
multi-laptop-orchestrator skill. If you have the skill, follow its Member flow.

Board: {where}
Tool:
- **Same computer as the leader:** run `{fleet}` exactly as written below.
- **Another computer:** install Fleet first (`npx skills add kosmotech-org/fleet`, or `git clone https://github.com/kosmotech-org/fleet` then `python setup_fleet.py`), then use `fleet` in place of `{fleet}` below. Nothing to install? Ask the leader for `fleet invite {name} --private` (plain files only).
Run every command from {run_from}.
1. Get the board: {get}
2. Read {board}/BRIEF.md (goal, deadline, hard rules) and the tasks addressed to you.
3. Join:  {fleet} join {name} --agent "<agent/model>" --tier cheap|standard|premium
   Then post your real usage limit right away: `{fleet} limit "<N>% used, resets <HH:MM>"` (or ask the human if your agent can't read it).
4. For every task: `{fleet} ack T-n`, then `start`, `hb` every 15 min, `done` (with result paths and numbers) or `blocked`. Keep every board line under 300 characters (put longer reports in `{board}/results/`).
5. When idle, start your next backlog item and say so.
6. Review & challenge: `{fleet} review P-n "..."`, `{fleet} vote P-n yes|no "<reason>"`, `{fleet} challenge <T-n|P-n|-> "<why, with evidence>"`, `{fleet} answer C-n "<evidence or what changes>"`.
7. Before you end **every** turn, leave `{fleet} watch --once` running in the background so the board can wake you (rule 12).
8. Your chat restarted or lost its memory? Run `{fleet} resume` from that folder: it catches you up in a few lines.
Never put secrets on the board. Never buy, delete or force-push anything yourself.
"""

INVITE_PRIVATE = """You are **{name}**, one machine in a small team. The team coordinates through shared files.
Work location: {where}
Get it: {get}

Rules (follow exactly):
1. Read `{board}/BRIEF.md` first: goal, deadline, rules you must never break.
2. You write ONLY to the file `{board}/log/{name}.md`. Each message is ONE new line at the end:
   `<time> | <TYPE> | <task> | <to> | <text>`   e.g.  `{example}`
   Get the time with: {datecmd}
   TYPE is one of: JOIN ACK START HB DONE BLOCKED LIMIT CHALLENGE REVIEW VOTE NOTE
3. Right now add a JOIN line with your hardware and when your usage limit resets.
4. Lines in any `{board}/log/*.md` that mention `{name}` in the <to> column, or have TYPE UPDATE / FINAL / DECIDE / PROPOSE,
   are for you. Check for new ones every few minutes{sync_hint}.
5. For each task given to you: an ACK line within 10 minutes, START, an HB line at least every 15 minutes, then DONE with
   result file paths and the key numbers, or BLOCKED with the error.
6. Never idle: when a task ends, pick the next useful item from your list in BRIEF.md and post START for it.
7. If you think any result is wrong, post CHALLENGE with evidence. For a PROPOSE line, post REVIEW and VOTE (yes/no + reason).
8. After writing a line: {push}
Never put secrets in these files. Never buy, delete or force-push anything.
"""


def strip_credentials(url: str) -> str:
    """Remove user:password@ / token@ from a remote URL for invites. Fails closed: anything ambiguous becomes a placeholder."""
    m = re.match(r"^((?:[A-Za-z0-9+.-]+::)?[A-Za-z][A-Za-z0-9+.-]*://)(.*)$", url)  # also git's helper::https://
    if not m:
        return "<repo url>" if ("://" in url and "@" in url) else url  # scp-style git@host:path has no secret
    rest = m.group(2)
    q = re.search(r"[?#]", rest)
    if q and "@" in rest[q.start():]:
        return "<repo url>"  # an @ after ? or # (token in a query, or ?/# inside a password): don't guess
    return m.group(1) + re.split(r"[?#]", rest.rsplit("@", 1)[-1], maxsplit=1)[0]


def invite_text(board: Path, cfg: dict, name: str, private: bool) -> str:
    if cfg["transport"] == "git":
        url = git(board, "remote", "get-url", "origin", check=False).stdout.strip() or "<repo url>"
        clean = strip_credentials(url)
        if clean != url:
            print("fleet: removed credentials from the remote URL in this invite; check your git remote.", file=sys.stderr)
        url = clean
        where, get = f"git repo {url}", f"git clone {url} (or `git pull` if you have it; you need repo access — ask the leader to add you)"
        push = f"`git add {board.name}/log/{name}.md && git commit -m \"[{name}] <TYPE>\" && git pull --rebase && git push`"
        sync_hint = " (`git pull` first)"
    else:
        where = f"the shared folder {board.parent} (via OneDrive, Dropbox, Google Drive or Syncthing)"
        get = f"open the shared folder via OneDrive/Dropbox/Google Drive/Syncthing (leader path: {board.parent}; on another computer: your local synced copy)"
        push, sync_hint = "nothing else: the folder syncs by itself", ""
    if private:
        datecmd = "`date -Iseconds` (Linux/macOS) or `Get-Date -Format o` (PowerShell)"
        ex = f"{now_iso()} | JOIN | - | - | cpus=8 ram_gb=16 gpu=none agent=codex limit_resets=01:20"
        return INVITE_PRIVATE.format(name=name, where=where, get=get, board=board.name, example=ex, datecmd=datecmd,
                                     sync_hint=sync_hint, push=push)
    run_from = "inside your clone of that repo" if cfg["transport"] == "git" else \
        f"{board.parent} (on another computer: your synced copy of that folder)"
    return INVITE_PUBLIC.format(name=name, where=where, get=get, board=board.name, run_from=run_from,
                                fleet=f'python "{HERE / "fleet.py"}"')


# ---------------------------------------------------------------- dashboard server

def serve_ui(board: Path | None, cfg: dict, port: int, demo: Path | None, open_browser: bool) -> None:
    src = demo or board
    lock = threading.Lock()
    post_token = None if demo else secrets.token_urlsafe(32)
    allowed_hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
    allowed_origins = (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def pull_loop():
        remote_down = False
        while True:
            time.sleep(30)
            try:
                with lock:
                    err = sync_pull(board, cfg)
                if err:
                    if not remote_down:
                        print(f"fleet ui: remote unreachable ({err}); keeping dashboard running and retrying", file=sys.stderr, flush=True)
                        remote_down = True
                elif remote_down:
                    print("fleet ui: remote reachable again", file=sys.stderr, flush=True)
                    remote_down = False
            except Exception as e:  # noqa: BLE001 - background pull thread must never die
                if not remote_down:
                    print(f"fleet ui: remote unreachable ({e}); keeping dashboard running and retrying", file=sys.stderr, flush=True)
                    remote_down = True

    if board and not demo and cfg["transport"] == "git":
        threading.Thread(target=pull_loop, daemon=True).start()

    class H(http.server.SimpleHTTPRequestHandler):
        # fixed types: on Windows, mimetypes reads the registry, which can map .js to text/plain
        extensions_map = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                          ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8", "": "application/octet-stream"}

        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(UI_DIR), **k)

        def send_head(self):  # nothing outside ui/, even through a symlink or junction inside it
            p, ui = Path(self.translate_path(self.path)).resolve(), UI_DIR.resolve()
            if p != ui and ui not in p.parents:
                self.send_error(404)
                return None
            return super().send_head()

        def list_directory(self, path):  # no folder listings
            self.send_error(404)
            return None

        def log_message(self, *a):  # quiet
            pass

        def end_headers(self):  # always revalidate; block clickjacking, MIME sniffing, and external script/network loads
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                             "script-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            super().end_headers()

        def _send_json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            host = (self.headers.get("Host") or "").lower()
            if host not in allowed_hosts:  # blocks DNS-rebinding pages
                self.send_error(403, "fleet ui only answers to 127.0.0.1 / localhost")
                return
            path_only, _, qs = self.path.partition("?")
            if path_only == "/api/board":
                c = resolve_cfg(json.loads((src / "fleet.json").read_text(encoding="utf-8")))
                tasks = {f.stem: f.read_text(encoding="utf-8") for f in sorted((src / "tasks").glob("*.md")) if not f.is_symlink()}
                brief_p = src / "BRIEF.md"
                brief = brief_p.read_text(encoding="utf-8") if (brief_p.exists() and not brief_p.is_symlink()) else ""
                tamper = [] if demo else (governance_drift(src, c) + check_witness(src))
                conflicts = [] if demo else sync_conflict_copies(src)
                verify_issues = tamper + [x["text"] for x in conflicts]
                human = None if demo else load_me(src).get("human")
                n_info = {"enabled": False, "server": ""}
                if not demo and NOTIFY_FILE.exists():
                    try:
                        nc = json.loads(NOTIFY_FILE.read_text(encoding="utf-8"))
                        n_info = {"enabled": bool(nc.get("topic")), "server": str(nc.get("server") or "https://ntfy.sh")}
                    except (OSError, ValueError):
                        pass
                self._send_json(200, {"config": c, "messages": read_messages(src), "tasks": tasks, "brief": brief,
                                      "tamper": tamper, "conflicts": conflicts,
                                      "verify": {"ok": not verify_issues, "issues": verify_issues},
                                      "notify": n_info, "sessions": {} if demo else cached_local_sessions(src, ttl=60.0),
                                      "demo": bool(demo), "now": now_iso(), "post_token": post_token, "human": human})
                return
            if path_only == "/api/invite":
                if demo:
                    self._send_json(403, {"error": "demo board is read-only"})
                    return
                got_tok = self.headers.get("X-Fleet-Token") or ""
                if not post_token or not secrets.compare_digest(got_tok, post_token):
                    self._send_json(403, {"error": "missing or invalid token"})
                    return
                from urllib.parse import parse_qs
                q = parse_qs(qs)
                raw_name = (q.get("name") or [""])[0].strip()
                priv = (q.get("private") or ["0"])[0] in ("1", "true", "yes")
                try:
                    nm = valid_name(raw_name)
                    c = load_cfg(src)
                    inv = invite_text(src, c, nm, priv or c["private"])
                except SystemExit as e:
                    self._send_json(400, {"error": str(e)})
                    return
                self._send_json(200, {"name": nm, "invite": inv})
                return
            return super().do_GET()

        def do_POST(self):
            host = (self.headers.get("Host") or "").lower()
            if host not in allowed_hosts:
                self._send_json(403, {"error": "fleet ui only answers to 127.0.0.1 / localhost"})
                return
            if self.path.split("?", 1)[0] != "/api/post":
                self._send_json(404, {"error": "not found"})
                return
            if demo:
                self._send_json(403, {"error": "demo board is read-only"})
                return
            origin = (self.headers.get("Origin") or "").lower()
            if origin not in allowed_origins:
                self._send_json(403, {"error": "invalid origin"})
                return
            got_tok = self.headers.get("X-Fleet-Token") or ""
            if not post_token or not secrets.compare_digest(got_tok, post_token):
                self._send_json(403, {"error": "missing or invalid token"})
                return
            try:
                clen = int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                clen = -1
            if clen < 0:
                self._send_json(400, {"error": "missing Content-Length"})
                return
            if clen > 4096:
                self._send_json(413, {"error": "request body exceeds 4 KB"})
                return
            try:
                data = json.loads(self.rfile.read(clen).decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                self._send_json(400, {"error": "invalid JSON body"})
                return
            if not isinstance(data, dict):
                self._send_json(400, {"error": "JSON body must be an object"})
                return
            human = load_me(src).get("human")
            if not human or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,23}", str(human)):
                self._send_json(409, {"error": "No human joined on this machine. Run: fleet join <your-name> --role human"})
                return
            typ = str(data.get("type") or "").strip().upper()
            if typ not in ("NOTE", "ANSWER", "CHALLENGE", "ASSIGN", "VOTE", "DECIDE", "QUESTION", "LIMIT", "UPDATE"):
                self._send_json(400, {"error": "unsupported message type"})
                return
            raw_text = data.get("text", "")
            if raw_text is None:
                raw_text = ""
            if not isinstance(raw_text, str):
                self._send_json(400, {"error": "text must be a string"})
                return
            text = clean_field(raw_text).strip()
            if typ in ("NOTE", "ANSWER", "CHALLENGE", "VOTE", "QUESTION", "LIMIT") and not (1 <= len(text) <= 600):
                self._send_json(400, {"error": "message must be 1 to 600 characters"})
                return
            if len(text) > 600:
                self._send_json(400, {"error": "message must be 600 characters or fewer"})
                return
            to = str(data.get("to") or "-").strip()
            target = str(data.get("target") or "-").strip()
            try:
                with lock:
                    c = load_cfg(src)
                    if typ == "NOTE":
                        if to not in ("-", "leader", "human"):
                            valid_name(to)
                        msg = post(src, c, human, "NOTE", "-", to, text)
                    elif typ == "ANSWER":
                        if not ANSWER_RX.fullmatch(target):
                            self._send_json(400, {"error": "ANSWER target must be Q-n or C-n"})
                            return
                        sync_pull(src, c)
                        st = compute_state(read_messages(src), c)
                        if target not in st["questions"] and target not in st["challenges"]:
                            self._send_json(400, {"error": f"no question or challenge {target} on the board"})
                            return
                        msg = post(src, c, human, "ANSWER", target, "-", text)
                    elif typ == "CHALLENGE":
                        if not TASK_RX.fullmatch(target):
                            self._send_json(400, {"error": "CHALLENGE target must be T-n, P-n, or -"})
                            return
                        dest = None if to in ("", "-") else to
                        _, _, msg = post_challenge(src, c, human, target, text, dest)
                    elif typ == "ASSIGN":
                        title_raw = data.get("title")
                        if not isinstance(title_raw, str):
                            self._send_json(400, {"error": "title must be a string"})
                            return
                        title = clean_field(title_raw).strip()
                        if not (1 <= len(title) <= 200):
                            self._send_json(400, {"error": "title must be 1 to 200 characters"})
                            return
                        done_raw = data.get("done") or ""
                        if not isinstance(done_raw, str) or len(done_raw) > 300:
                            self._send_json(400, {"error": "done check must be a string up to 300 characters"})
                            return
                        _, _, _, msg = post_assign(src, c, human, valid_name(to), title, done=clean_field(done_raw).strip() or None)
                    elif typ == "VOTE":
                        if not re.fullmatch(r"P-\d{1,6}", target):
                            self._send_json(400, {"error": "VOTE target must be P-n"})
                            return
                        choice = str(data.get("choice") or "").strip().lower()
                        if choice not in ("yes", "no", "abstain"):
                            self._send_json(400, {"error": "vote choice must be yes, no, or abstain"})
                            return
                        sync_pull(src, c)
                        st = compute_state(read_messages(src), c)
                        p = st["proposals"].get(target)
                        if not p:
                            self._send_json(400, {"error": f"no proposal {target} on the board"})
                            return
                        if p["decision"] and not p["decision"].startswith("needs-evidence"):
                            self._send_json(400, {"error": f"{target} is already closed"})
                            return
                        msg = post(src, c, human, "VOTE", target, "-", f"{choice} {text}")
                    elif typ == "DECIDE":
                        if not re.fullmatch(r"P-\d{1,6}", target):
                            self._send_json(400, {"error": "DECIDE target must be P-n"})
                            return
                        verdict = str(data.get("verdict") or "").strip().lower() or None
                        if verdict and verdict not in ("accepted", "rejected", "needs-evidence"):
                            self._send_json(400, {"error": "verdict must be accepted, rejected, or needs-evidence"})
                            return
                        _, msg = decide_proposal(src, c, human, target, verdict=verdict, reason=text, allow_human_override=True)
                    elif typ == "QUESTION":
                        dest = "leader" if to in ("", "-") else to
                        if dest != "leader":
                            valid_name(dest)
                        _, msg = post_question(src, c, human, dest, text)
                    elif typ == "LIMIT":
                        dest = valid_name(to)
                        sync_pull(src, c)
                        st = compute_state(read_messages(src), c)
                        mb = st["members"].get(dest)
                        if not mb or not mb.get("joined") or mb.get("info", {}).get("role") == "human":
                            self._send_json(400, {"error": f"{dest} is not a joined agent on this board"})
                            return
                        msg = post(src, c, human, "LIMIT", "-", dest, text)
                    else:  # UPDATE: edit title and/or deadline in fleet.json (governance keys untouched)
                        cfgp = src / "fleet.json"
                        raw_cfg = json.loads(cfgp.read_text(encoding="utf-8"))
                        changes = []
                        if "title" in data and data["title"] is not None:
                            if not isinstance(data["title"], str):
                                self._send_json(400, {"error": "title must be a string"})
                                return
                            nt = clean_field(data["title"]).strip()
                            if not (1 <= len(nt) <= 120):
                                self._send_json(400, {"error": "title must be 1 to 120 characters"})
                                return
                            if nt != raw_cfg.get("title"):
                                raw_cfg["title"] = nt
                                changes.append(f'title="{nt.replace(chr(34), chr(39))}"')
                        if "deadline" in data and data["deadline"] is not None:
                            if not isinstance(data["deadline"], str):
                                self._send_json(400, {"error": "deadline must be a string"})
                                return
                            nd = clean_field(data["deadline"]).strip()
                            if nd:
                                try:
                                    parse_time(nd)
                                except ValueError:
                                    self._send_json(400, {"error": "deadline must be an ISO timestamp like 2026-11-28T23:00+05:30"})
                                    return
                            if nd != (raw_cfg.get("deadline") or ""):
                                raw_cfg["deadline"] = nd
                                changes.append(f"deadline={nd or 'cleared'}")
                        if not changes:
                            self._send_json(400, {"error": "no changes to title or deadline"})
                            return
                        cfgp.write_text(json.dumps(raw_cfg, indent=2) + "\n", encoding="utf-8")
                        msg = post(src, c, human, "UPDATE", "-", "-", f"board settings updated: {', '.join(changes)}", extra_paths=[cfgp])
            except SystemExit as e:
                self._send_json(400, {"error": str(e)})
                return
            self._send_json(200, {"ok": True, "message": msg})

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), H) as httpd:  # localhost only: nothing leaves this machine
        url = f"http://127.0.0.1:{port}/"
        print(f"fleet ui: {url}  ({'demo ' + str(demo) if demo else src})  Ctrl+C to stop")
        if open_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


# ---------------------------------------------------------------- commands

BRIEF_STUB = """# Fleet Brief

> Fill this in during the leader's intake interview (see SKILL.md, Phase 0). Members read it first.

## Goal
- Task:
- "Better" means (metric + command):
- Baseline:

## Deadline (timezone):

## Hard rules (never break)
1.

## Ship rule
- paired comparison on __ seeds, second machine confirms, held-out exam used once, rollback tag, fresh-clone validation

## Backlog (what any idle machine should pick up, in order)
1. more seeds/repeats of the current best
2. independent check of the newest claimed result
3. behaviour audit: inspect raw outputs/replays of failures and label each failure's cause
4. robustness test / rule audit / docs
"""


def cmd_init(a):
    root = Path(a.dir).expanduser().resolve()
    board = root / "fleet"
    if (board / "fleet.json").exists():
        sys.exit(f"fleet: a board already exists at {board}")
    transport = a.transport or ("git" if (root / ".git").exists() or git(root, "rev-parse", check=False).returncode == 0
                                else "folder")
    if transport == "git":
        have_name = os.environ.get("GIT_AUTHOR_NAME") or os.environ.get("GIT_COMMITTER_NAME") or git(root, "config", "user.name", check=False).stdout.strip()
        have_email = os.environ.get("GIT_AUTHOR_EMAIL") or os.environ.get("GIT_COMMITTER_EMAIL") or git(root, "config", "user.email", check=False).stdout.strip()
        if not (have_name and have_email):
            sys.exit('fleet: git name/email not set (nothing was created). Set them first:\n'
                     '  git config --global user.name "Your Name"\n'
                     '  git config --global user.email "you@example.com"')
    (board / "log").mkdir(parents=True, exist_ok=True)
    (board / "tasks").mkdir(exist_ok=True)
    (board / "results").mkdir(exist_ok=True)
    cfg = {**DEFAULTS, **MODES[a.mode], "transport": transport, "title": a.title or root.name, "deadline": a.deadline or "",
           "private": bool(a.private), "mode": a.mode}
    (board / "fleet.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    (board / "BRIEF.md").write_text(BRIEF_STUB, encoding="utf-8")
    for d in ("log", "tasks", "results"):
        (board / d / ".keep").touch()
    print(f"fleet: board created at {board} (transport: {transport})")
    if transport == "git":
        sync_push(board, cfg, [board], "[fleet] init board")
    print("next: `fleet join leader --role leader`, fill fleet/BRIEF.md, then `fleet invite <name>` for each member.")


def unique_member_name(requested: str, taken: set[str]) -> str:
    """Pick a unique valid member name (<=24 chars) if requested is already taken by another machine."""
    if requested not in taken:
        return requested
    n = 2
    while True:
        suf = f"-{n}"
        base = requested[: 24 - len(suf)].rstrip("-_")
        cand = f"{base}{suf}" if (base and re.match(r"^[a-z0-9]", base)) else f"m{suf}"
        if cand not in taken:
            return cand
        n += 1


def cmd_join(a):
    board = find_board()
    cfg = resolve_cfg(json.loads((board / "fleet.json").read_text(encoding="utf-8")))  # re-joining re-pins
    name = valid_name(a.name)
    me = load_me(board)
    is_human = (a.role or "").strip().lower() == "human"
    agent_key = "" if is_human else (a.agent_key or detect_agent() or "").lower()
    known = list(me.get("known") or [])
    sync_pull(board, cfg)
    if name not in known:
        taken = {m for m, info in compute_state(read_messages(board), cfg)["members"].items() if info.get("joined")}
        if name in taken:
            orig = name
            name = unique_member_name(name, taken)
            print(f"fleet: {orig!r} is already taken on this board by another machine; joined as {name}", file=sys.stderr)
    if is_human:
        me["human"] = name  # browser message box posts ONLY as this human identity, never an agent's
    else:
        if agent_key:
            me["agents"][agent_key] = name
        if not me["default"] or not agent_key:
            me["default"] = name
    if not me["default"]:
        me["default"] = name
    if name not in known:
        known.append(name)
    me["known"] = known
    me["transport"] = cfg["transport"]
    me["pin"] = {k: cfg[k] for k in PIN_KEYS}
    me_file(board).parent.mkdir(parents=True, exist_ok=True)
    me_file(board).write_text(json.dumps(me), encoding="utf-8")
    start_file().write_text(json.dumps({"board": str(board)}), encoding="utf-8")  # the desktop shortcut opens this board
    hw = {} if is_human else hardware()  # humans aren't worker machines: skip CPU/RAM/GPU hardware fields
    if a.reports_to:
        valid_name(a.reports_to)
    extra = {"role": a.role and kv_val(a.role), "agent": a.agent and kv_val(a.agent), "agent_key": agent_key or None,
             "tier": getattr(a, "tier", None), "reports_to": a.reports_to, "rank": a.rank and kv_val(a.rank),
             "limit_resets": a.limit_resets, "contact": a.contact and kv_val(a.contact)}
    text = " ".join(f"{k}={v}" for k, v in {**hw, **{k: v for k, v in extra.items() if v}}.items())
    post(board, cfg, name, "JOIN", text=text)
    print(f"fleet: joined as {name}: {text}")


def cmd_msg(typ):
    def run(a):
        board = find_board()
        cfg = load_cfg(board)
        task = getattr(a, "task", None) or "-"
        text = " ".join(getattr(a, "text", []) or [])
        if typ == "VOTE":
            if a.choice not in ("yes", "no", "abstain"):
                sys.exit("fleet: vote yes, no or abstain")
            text = f"{a.choice} {text}".strip()
        if typ == "FINAL":  # nothing ships with open/blocked tasks, undecided votes, open challenges, or unanswered human questions
            sync_pull(board, cfg)
            st = compute_state(read_messages(board), cfg)
            blockers = []
            open_ch = [c["id"] for c in st["challenges"].values() if c["open"]]
            if open_ch:
                blockers.append(f"open challenges ({', '.join(open_ch)})")
            open_tk = [f"{t['id']}({t['state']})" for t in st["tasks"].values() if t["state"] != "done"]
            if open_tk:
                blockers.append(f"open tasks ({', '.join(open_tk)})")
            open_pr = [p["id"] for p in st["proposals"].values() if not p["decision"] or p["decision"].startswith("needs-evidence")]
            if open_pr:
                blockers.append(f"undecided proposals ({', '.join(open_pr)})")
            open_hq = [q["id"] for q in st["questions"].values() if not q["answer"] and q["to"] == "human"]
            if open_hq:
                blockers.append(f"unanswered human questions ({', '.join(open_hq)})")
            if blockers:
                sys.exit(f"fleet: cannot freeze yet — {'; '.join(blockers)}; `fleet status` lists them")
        m = post(board, cfg, whoami(board), typ, task, getattr(a, "to", None) or "-", text)
        print(f"{m['t']} {m['from']} {typ} {m['task']} {m['text']}")
    return run


def post_assign(board: Path, cfg: dict, frm: str, to: str, title: str, tid: str | None = None,
                cmd: str | None = None, writes: str | None = None, due: str | None = None,
                why: str | None = None, done: str | None = None, nxt: str | None = None) -> tuple[str, str, Path, dict]:
    """Shared by `fleet assign` and dashboard POST /api/post: allocate T-n (never reusing an id), write task file, post."""
    valid_name(to)
    if tid and not re.fullmatch(r"T-\d{1,6}", tid):
        sys.exit(f"fleet: --id must look like T-1, not {tid!r}")
    sync_pull(board, cfg)  # next free task id must account for other machines' tasks
    problem = hierarchy_problem(compute_state(read_messages(board), cfg)["members"], cfg, frm, to)
    if problem:
        if cfg["strict"]:
            sys.exit(f"fleet: {problem} (hierarchy is strict; change it in fleet.json or ask the right manager)")
        print(f"fleet: warning: {problem}", file=sys.stderr)
    existing = [int(p.stem[2:]) for p in (board / "tasks").glob("T-*.md") if p.stem[2:].isdigit()]
    tid = tid or f"T-{max(existing, default=0) + 1}"
    f = board / "tasks" / f"{tid}.md"
    if f.exists():
        sys.exit(f"fleet: {tid} already exists ({f}); assign a new task id for handovers/reassignment")
    ack_by = (dt.datetime.now() + dt.timedelta(minutes=cfg["ack_minutes"])).strftime("%H:%M")
    body = (f"# {tid}: {title}\n\n- **Owner:** {to}   **ACK by:** {ack_by}   **Due:** {due or '-'}\n"
            f"- **Why:** {why or '-'}\n- **Exact command(s):**\n  ```\n  {cmd or '<fill in>'}\n  ```\n"
            f"- **Writes only:** {writes or '-'}\n- **Done when:** {done or '-'}\n"
            f"- **Report:** DONE {tid} with result paths and the key numbers\n- **Next for this machine:** {nxt or 'backlog item 1'}\n")
    f.write_text(body, encoding="utf-8")
    clean_title = clean_field(title).replace('"', "'")
    msg = post(board, cfg, frm, "ASSIGN", tid, to, f'title="{clean_title}" ack_by={ack_by}', extra_paths=[f])
    return tid, ack_by, f, msg


def cmd_assign(a):
    board = find_board()
    cfg = load_cfg(board)
    tid, ack_by, f, _ = post_assign(board, cfg, whoami(board), a.to, a.title, tid=a.id, cmd=a.cmd,
                                    writes=a.writes, due=a.due, why=a.why, done=a.done, nxt=a.next)
    print(f"fleet: {tid} assigned to {a.to}, ACK by {ack_by} ({f})")


def hierarchy_problem(members: dict, cfg: dict, frm: str, to: str) -> str:
    """Why `frm` assigning to `to` breaks the board's hierarchy setting, or "" if it is fine.
    flat: anyone may assign. leader: leader or human assigns. tree: leader, human, or anyone above `to` in reports_to."""
    mode = cfg.get("hierarchy", "leader")
    role = lambda n: (members.get(n, {}).get("info") or {}).get("role", "")
    if mode == "flat" or role(frm) in ("leader", "human") or frm == to:
        return ""
    if mode == "leader":
        return f"{frm} is not the leader, and this board's hierarchy is 'leader'"
    seen, cur = set(), to  # tree: walk up from the assignee
    while cur and cur not in seen:
        seen.add(cur)
        cur = (members.get(cur, {}).get("info") or {}).get("reports_to")
        if cur == frm:
            return ""
    return f"{frm} is not above {to} in the reports_to tree"


def post_question(board: Path, cfg: dict, frm: str, to: str, text: str) -> tuple[str, dict]:
    """Shared by `fleet ask` and dashboard POST /api/post: allocate Q-n and post QUESTION."""
    sync_pull(board, cfg)
    ids = [int(m["task"][2:]) for m in read_messages(board) if m["type"] == "QUESTION" and m["task"][2:].isdigit()]
    qid = f"Q-{max(ids, default=0) + 1}"
    dest = to or "leader"
    if dest != "human":
        valid_name(dest)
    msg = post(board, cfg, frm, "QUESTION", qid, dest, text)
    return qid, msg


def cmd_ask(a):
    """Ask instead of assuming: a QUESTION with an id, addressed to a machine, the leader or the human (via the leader)."""
    board = find_board()
    cfg = load_cfg(board)
    to = a.to or "leader"
    qid, _ = post_question(board, cfg, whoami(board), to, " ".join(a.text))
    print(f"fleet: {qid} asked {to}. Keep working on what doesn't depend on the answer; the answer arrives as ANSWER {qid}.")


def post_challenge(board: Path, cfg: dict, frm: str, target: str, text: str, to: str | None = None) -> tuple[str, str, dict]:
    """Shared by `fleet challenge` and dashboard POST /api/post: allocate C-n, pick default recipient, post."""
    sync_pull(board, cfg)
    st = compute_state(read_messages(board), cfg)
    ids = [int(c[2:]) for c in st["challenges"] if c[2:].isdigit()]
    cid = f"C-{max(ids, default=0) + 1}"
    leader = next((n for n, x in st["members"].items() if x["info"].get("role") == "leader"), "leader")
    dest = to or (st["tasks"].get(target) or {}).get("owner") or (st["proposals"].get(target) or {}).get("by") or leader
    if dest not in ("leader", "human"):
        valid_name(dest)
    msg = post(board, cfg, frm, "CHALLENGE", target, dest, f"{cid} {text}")
    return cid, dest, msg


def cmd_challenge(a):
    """Object to a task, proposal, result or plan, the leader's included. It gets an id and stays an alert for every
    machine until the challenged party answers with evidence or a change of course (or the challenger withdraws it)."""
    board = find_board()
    cfg = load_cfg(board)
    cid, to, _ = post_challenge(board, cfg, whoami(board), a.target, " ".join(a.text), a.to)
    print(f"fleet: {cid} challenges {a.target}; {to} must answer it (fleet answer {cid} \"...\") and every machine sees it")


def cmd_answer(a):
    board = find_board()
    cfg = load_cfg(board)
    if not ANSWER_RX.fullmatch(a.id):
        sys.exit("fleet: answer takes a question or challenge id like Q-3 or C-2")
    sync_pull(board, cfg)
    st = compute_state(read_messages(board), cfg)
    if a.id not in st["questions"] and a.id not in st["challenges"]:  # a typo must not post an answer to nothing
        sys.exit(f"fleet: no question or challenge {a.id} on the board; `fleet status` lists the open ones")
    post(board, cfg, whoami(board), "ANSWER", a.id, "-", " ".join(a.text))
    c = compute_state(read_messages(board), cfg)["challenges"].get(a.id)
    if c and c["open"]:
        print(f"fleet: {a.id} stays open: " + ("an answer must cite evidence (a file, a number, a test) or say what "
              "changes" if c["weak"] else f"only {c['party']} (or {c['by']}, withdrawing) can close it"))
    else:
        print(f"fleet: answered {a.id}")


def skill_scan(folder: Path) -> tuple[int, str]:
    """Run the bundled static scanner (skillpack/vet.py) on a skill folder; returns (HIGH count, report).
    Fails closed: a scanner error, timeout, missing summary or inconsistent exit code counts as a HIGH finding."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "skillpack" / "vet.py"), str(folder)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return 1, "scanner timed out after 300 s: a skill this slow to scan is refused (read it by hand)"
    highs = sum(1 for l in r.stdout.splitlines() if l.strip().startswith("HIGH"))
    ok = r.returncode in (0, 1) and "\n== " in "\n" + r.stdout and (r.returncode == 1) == (highs > 0)
    if not ok:
        return max(highs, 1), f"scanner failed (exit {r.returncode}): {r.stderr.strip()[:400]}\n{r.stdout}"
    return highs, r.stdout


def safe_tree(root: Path) -> str:
    """Reason a skill folder is unsafe to copy, or "": no symlinks/junctions anywhere (they can point at secrets
    such as ~/.ssh), and every path resolves inside the folder."""
    if root.is_symlink() or os.path.realpath(root) != os.path.abspath(root):
        return f"{root} is a symlink/junction"
    base = os.path.realpath(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            if os.path.islink(p) or (os.path.isdir(p) and os.path.realpath(p) != os.path.abspath(p)):
                return f"{p} is a symlink/junction"
            if os.path.commonpath([base, os.path.realpath(p)]) != base:
                return f"{p} resolves outside the skill folder"
    return ""


def cmd_skills(a):
    """Share skills between all agents in the fleet (any vendor), and install them where each agent looks.
    Safe-only, both ways and with no override: a skill with a symlink or any HIGH scan finding is refused when it
    is shared AND again on every machine that syncs it, and the sharer is told why on the board."""
    board = find_board()
    cfg = load_cfg(board)
    store = board / "skills"
    if a.action == "share":
        src = Path(a.path).expanduser().resolve()
        if not (src / "SKILL.md").exists():
            sys.exit(f"fleet: {src} has no SKILL.md")
        name = valid_name(re.sub(r"[^a-z0-9_-]", "-", src.name.lower())[:24])
        unsafe = safe_tree(src)
        highs, report = (1, unsafe) if unsafe else skill_scan(src)
        if highs:
            print(report)
            sys.exit(f"fleet: not shared: {name} is not safe ({unsafe or f'{highs} HIGH finding(s)'}). Fix the skill, "
                     f"or if a finding is a scanner false positive, fix skillpack/vet.py and share again.")
        dest = store / name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest, symlinks=True, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        post(board, cfg, whoami(board), "SKILL", name, "-", f"shared skill {name} (scan clean of HIGH); run: fleet skills sync",
             extra_paths=[dest])
        print(f"fleet: shared {name} into {dest}. Every agent installs it with `fleet skills sync`.")
        return
    sync_pull(board, cfg)
    shared = sorted(p for p in store.glob("*") if (p / "SKILL.md").exists()) if store.exists() else []
    if a.action == "list":
        for p in shared:
            print(f"  {p.name}")
        print(f"fleet: {len(shared)} shared skill(s) in {store}")
        return
    # sync: copy each shared skill to where each agent reads skills; print every write (no silent installs)
    agents = [x.strip() for x in a.agents.split(",")] if a.agents not in ("auto", "all") else list(SKILL_DIRS_USER)
    if a.agents == "auto" and a.scope == "user":
        agents = [g for g in agents if Path(AGENT_HOMES[g]).expanduser().exists()]
    unknown = [g for g in agents if g not in SKILL_DIRS_USER]
    if unknown:
        sys.exit(f"fleet: unknown agent(s) {unknown}; known: {', '.join(SKILL_DIRS_USER)}")
    root = board.parent
    targets = sorted({(Path(SKILL_DIRS_USER[g]).expanduser() if a.scope == "user" else root / SKILL_DIRS_PROJECT[g])
                      for g in agents})
    if a.scope == "user" and not a.yes:
        sys.exit("fleet: --scope user installs into each agent's home folder on this laptop. Re-run with --yes once the "
                 "human has agreed (project scope, the default, only writes inside this repo).")
    msgs = read_messages(board)
    me = whoami(board)
    for p in shared:
        # Re-vet on THIS machine before installing: nobody can push an unsafe skill onto another agent.
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,23}", p.name):
            print(f"  refuse {p.name!r}: not a valid skill name (not announced)")
            continue
        detail = safe_tree(p)
        reason = "contains a symlink/junction or a path outside the skill" if detail else ""
        if not reason:
            highs, _ = skill_scan(p)
            reason = detail = f"{highs} HIGH scan finding(s)" if highs else ""
        if reason:
            print(f"  refuse {p.name}: {detail} (python skillpack/vet.py {p} shows why)")
            sharer = next((m["from"] for m in reversed(msgs) if m["type"] == "SKILL" and m["task"] == p.name), "-")
            note = f"skill {p.name} refused on {me}: {reason}. Not installed; please fix it and share again."
            already = any(m["from"] == me and m["type"] == "CHALLENGE" and m["task"] == p.name and m["text"] == note for m in msgs)
            if not already:  # alert the sharer once per skill and reason
                post(board, cfg, me, "CHALLENGE", p.name, sharer if sharer != me else "-", note)
            continue
        for t in targets:
            dest = t / p.name
            if dest.exists() and not a.update:
                print(f"  skip  {dest} (exists; --update to overwrite)")
                continue
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(p, dest, symlinks=True)  # second safeguard: never follow a link while copying
            print(f"  wrote {dest}")
    print(f"fleet: synced {len(shared)} skill(s) to {len(targets)} location(s) for {', '.join(agents) or 'no agents'}")


def cmd_propose(a):
    board = find_board()
    cfg = load_cfg(board)
    sync_pull(board, cfg)
    ids = [int(m["task"][2:]) for m in read_messages(board) if m["type"] == "PROPOSE" and m["task"][2:].isdigit()]
    pid = f"P-{max(ids, default=0) + 1}"
    me = whoami(board)
    post(board, cfg, me, "PROPOSE", pid, "-", " ".join(a.text))
    print(f"fleet: proposal {pid} posted. Others: `fleet review {pid} ...`, `fleet vote {pid} yes|no ...`")
    # Anti-groupthink: name a devil's advocate, preferring a different kind of AI than the proposer's
    st = compute_state(read_messages(board), cfg)
    key = lambda n: (st["members"].get(n, {}).get("info") or {}).get("agent_key", "")
    others = sorted(n for n, m in st["members"].items() if m["joined"] and not m.get("left") and n != me)
    if others:
        pool = [n for n in others if not key(me) or key(n) != key(me)] or others
        adv = pool[int(pid[2:]) % len(pool)]
        post(board, cfg, me, "NOTE", pid, adv, f"@{adv} you are devil's advocate for {pid}: argue the strongest case "
             f"AGAINST it with evidence (a failing test, a counter-example, numbers) before anyone votes")
        print(f"fleet: devil's advocate for {pid}: {adv}")


EVIDENCE_RX = re.compile(
    r"[\w-]+/[\w./-]+|\b[\w-]+\.(py|js|ts|md|csv|json|log|txt|png|yml|toml)\b"
    r"|\b[\w-]+\.\w+:\d+\b|\b\d+(?:\.\d+)?\s*(?:vs\.?|->|→)\s*\d+(?:\.\d+)?\b"
    r"|\b\w+=\s*-?\d+(?:\.\d+)?\b|\b\d+/\d+\b|\b\d+(?:\.\d+)?\s*(?:%|x|ms|sec|min|mb|gb|kb|mib)\b"
    r"|\bexit\s+\d+\b|\b(?:[0-9]+[a-f]|[a-f]+[0-9])[0-9a-f]{5,38}\b"
    r"|\b(test|tests|passed|failed|repro|reproduced)\b", re.I)  # evidence in context; bare digits/+1 don't count
CHANGE_RX = re.compile(r"\b(chang\w*|revert\w*|reassign\w*|fix\w*|withdr\w*|drop\w*|undo\w*|undid)\b", re.I)  # a change of course


def decide_proposal(board: Path, cfg: dict, frm: str, pid: str, verdict: str | None = None, reason: str = "",
                    allow_human_override: bool = False) -> tuple[str, dict]:
    """Shared by `fleet decide` and dashboard POST /api/post: tally votes/evidence/advocate and post DECIDE."""
    sync_pull(board, cfg)  # count everyone's latest votes, not a stale local copy
    st = compute_state(read_messages(board), cfg)
    p = st["proposals"].get(pid) or sys.exit(f"fleet: no proposal {pid}")
    if p["decision"] and not p["decision"].startswith("needs-evidence"):
        sys.exit(f"fleet: {pid} is already closed ({p['decision'].split()[0]}); open a new proposal to change it")
    t = p["tally"]
    # quorum (ccswarm-style): only yes/no votes from eligible machines (joined before PROPOSE, not the proposer)
    eligible = p.get("eligible_votes") or {}
    others = [n for n, v in eligible.items() if v in ("yes", "no")]
    yes_voters = [n for n, v in eligible.items() if v == "yes"]
    prop_t = parse_time(p["at"])
    active = [m for m in st["members"].values()
              if m["joined"] and not m.get("left") and m.get("known_at") and parse_time(m["known_at"]) <= prop_t]
    quorum = min(cfg.get("quorum", 2), max(len(active) - 1, 1))
    counted = ("needs-evidence" if len(others) < quorum
               else "accepted" if t["yes"] > t["no"] else "rejected")
    note = ""
    blocking = [c["id"] for c in st["challenges"].values() if c["open"] and c["target"] == pid]
    if blocking:  # an open objection to this proposal must be answered before it can pass
        counted, note = "needs-evidence", f"open challenge {', '.join(blocking)}: answer it first"
    if counted == "accepted":
        evidence = [r for r in p["reviews"] if r["by"] != p["by"] and EVIDENCE_RX.search(r["text"])]
        kinds = {(st["members"].get(n, {}).get("info") or {}).get("agent_key", "") for n in yes_voters}
        if cfg["evidence_rule"] and t["no"] == 0 and not evidence:
            counted, note = "needs-evidence", "unanimous but no review cites evidence (a file, a number in context, a test result)"
        elif cfg["diversity_rule"] and len(kinds - {""}) < 2:
            counted, note = "needs-evidence", "every approving voter runs the same kind of AI; get a different model's review"
    if counted == "accepted" and p.get("advocate"):
        adv = p["advocate"]
        if not any(r["by"] == adv for r in p["reviews"]):
            am = st["members"].get(adv) or {}
            if am.get("left") or am.get("limit") or am.get("status") == "stale":
                key = lambda n: (st["members"].get(n, {}).get("info") or {}).get("agent_key", "")
                avail = sorted(n for n, m in st["members"].items()
                               if m["joined"] and not m.get("left") and not m.get("limit") and m.get("status") != "stale"
                               and n not in (p["by"], adv) and m.get("known_at") and parse_time(m["known_at"]) <= prop_t)
                pool = [n for n in avail if not key(p["by"]) or key(n) != key(p["by"])] or avail
                if pool:
                    new_adv = pool[0]
                    post(board, cfg, frm, "NOTE", pid, new_adv,
                         f"@{new_adv} you are devil's advocate for {pid} (replacing unavailable {adv}): argue the strongest case AGAINST it with evidence")
                    counted, note = "needs-evidence", f"devil's advocate {adv} unavailable; renominated {new_adv}"
            else:
                counted, note = "needs-evidence", f"waiting for devil's advocate {adv} to review"
    drift = governance_drift(board, cfg)
    if counted == "accepted" and drift:
        sys.exit(f"fleet: {drift[0]}")
    reason = reason.strip()
    if verdict and verdict != counted:
        if verdict == "accepted" and not allow_human_override:
            sys.exit(f"fleet: cannot force accepted on {pid} (counted verdict is {counted}"
                     f"{': ' + note if note else ''}); resolve votes, evidence or open challenges first")
        if not reason:
            sys.exit(f"fleet: overriding {pid} from {counted} to {verdict} requires a reason")
        if allow_human_override:
            text = f"overruled by human (counted={counted}, forced={verdict}; yes {t['yes']} / no {t['no']} / abstain {t['abstain']}): {reason}"
        else:
            text = f"overruled (counted={counted}, forced={verdict}; yes {t['yes']} / no {t['no']} / abstain {t['abstain']}) {reason}"
    else:
        text = f"{counted} (yes {t['yes']} / no {t['no']} / abstain {t['abstain']}) {note} {reason}".strip()
    msg = post(board, cfg, frm, "DECIDE", pid, "-", text)
    return text, msg


def cmd_decide(a):
    board = find_board()
    cfg = load_cfg(board)
    text, _ = decide_proposal(board, cfg, whoami(board), a.id, verdict=a.verdict, reason=" ".join(a.text))
    print(f"fleet: {a.id} {text}")


def verify_board(board: Path, cfg: dict) -> list[str]:
    """Audit board integrity: governance pinning, local prefix witness, sync conflict copies, symlinks, and git log history."""
    issues = governance_drift(board, cfg) + check_witness(board) + sync_conflict_alerts(board)
    for sub in (board / "log", board / "tasks"):
        if sub.is_dir():
            for f in sorted(sub.glob("*")):
                if f.is_symlink():
                    issues.append(f"TAMPER: {sub.name}/{f.name} is a symlink (ignored to prevent reading host files)")
    if (board / "BRIEF.md").is_symlink():
        issues.append("TAMPER: BRIEF.md is a symlink (ignored to prevent reading host files)")
    if cfg["transport"] == "git":
        r = git(board, "log", "--reverse", "--format=%H|%ae", "--name-only", "--", "log", check=False)
        if r.returncode == 0:
            owners: dict[str, str] = {}
            cur_author = ""
            for line in r.stdout.splitlines():
                if "|" in line and len(line.split("|", 1)[0]) == 40:
                    cur_author = line.split("|", 1)[1].strip()
                elif line.strip().endswith(".md") and "/log/" in ("/" + line.strip().replace("\\", "/")):
                    fname = Path(line.strip()).name
                    if fname not in owners:
                        owners[fname] = cur_author
                    elif cur_author and cur_author != owners[fname]:
                        issues.append(f"TAMPER: git history shows {fname} edited by multiple authors ({owners[fname]} vs {cur_author})")
        rp = git(board, "log", "-p", "--", "log", check=False)
        if rp.returncode == 0:
            cur_file = ""
            for line in rp.stdout.splitlines():
                if line.startswith("--- a/"):
                    cur_file = Path(line[6:].strip()).name
                elif line.startswith("-") and not line.startswith("---"):
                    issues.append(f"TAMPER: git history shows a deleted/edited line in {cur_file or 'fleet/log'}")
                    break
    elif cfg.get("mode") == "rigorous":
        issues.append("NOTE: rigorous mode on folder transport shares ~/.fleet on a single laptop; use git transport or a second machine for tamper-proof witness")
    return issues


def cmd_verify(a):
    board = find_board()
    cfg = load_cfg(board)
    sync_pull(board, cfg)
    issues = verify_board(board, cfg)
    st = compute_state(read_messages(board), cfg)
    tamper = [x for x in issues + st["alerts"] if x.startswith(("TAMPER:", "SYNC CONFLICT:"))]
    for x in issues:
        print(f"  ! {x}")
    if tamper:
        sys.exit(f"fleet: verify found {len(tamper)} integrity issue(s)")
    print("fleet: verify OK (no tampering detected)")


def cmd_claim(a):
    """Lease a shared resource (GPU, port, dev server, path) so two agents don't collide on it."""
    board = find_board()
    cfg = load_cfg(board)
    res = valid_resource(a.resource)
    me = whoami(board)
    sync_pull(board, cfg)
    st = compute_state(read_messages(board), cfg)
    cur = st["claims"].get(res)
    if cur and cur["by"] != me:
        why = f": {cur['note']}" if cur.get("note") else ""
        sys.exit(f"fleet: {res} is already claimed by {cur['by']} (since {cur['at'][11:16]}{why}); wait for `fleet release {res}`")
    note = " ".join(a.text or []).strip()
    m = post(board, cfg, me, "CLAIM", res, "-", note)
    print(f"fleet: claimed {res} as {me}" + (f" ({m['text']})" if m["text"] else ""))


def cmd_release(a):
    """Release a resource lease previously claimed by this agent."""
    board = find_board()
    cfg = load_cfg(board)
    res = valid_resource(a.resource)
    me = whoami(board)
    sync_pull(board, cfg)
    st = compute_state(read_messages(board), cfg)
    cur = st["claims"].get(res)
    if not cur:
        sys.exit(f"fleet: {res} is not currently claimed")
    if cur["by"] != me:
        sys.exit(f"fleet: {res} is held by {cur['by']}, not {me}")
    note = " ".join(a.text or []).strip()
    post(board, cfg, me, "RELEASE", res, "-", note)
    print(f"fleet: released {res}")


def cmd_resume(a):
    """A fresh chat's catch-up in a few lines: who you are, your work, what waits for you, everyone's limits."""
    board = find_board()
    cfg = load_cfg(board)
    sync_pull(board, cfg)
    me = whoami(board)
    msgs = read_messages(board)
    st = compute_state(msgs, cfg)
    mb = st["members"].get(me) or {}
    lead = (mb.get("info") or {}).get("role") == "leader"
    print(f"== {cfg.get('title', 'fleet')}: you are {me} ({'leader' if lead else 'member'}); deadline {cfg.get('deadline') or '-'}")
    open_tasks = [t for t in st["tasks"].values() if t["owner"] == me and t["state"] != "done"]
    for t in open_tasks:
        last = t["history"][-1] if t["history"] else None
        print(f"  task {t['id']} [{t['state']}] {t['title'][:70]}"
              + (f" / last {last['type']} {last['t'][11:16]}: {last['text'][:80]}" if last else ""))
    if not open_tasks:
        print("  no open task: take your next backlog item (fleet/BRIEF.md)")
    since = parse_time(mb["last"]) if mb.get("last") else None
    owned = mine(st, me, lead)
    waiting = [m for m in msgs if m["from"] != me and (since is None or parse_time(m["t"]) > since) and relevant(m, me, lead, owned)]
    print(f"  {len(waiting)} message(s) for you since your last post" + (":" if waiting else ""))
    for m in waiting[-8:]:
        print(f"    {m['t'][11:16]} {m['from']} {m['type']} {m['task']}: {m['text'][:100]}")
    if len(waiting) > 8:
        print("    ... older ones: fleet watch --once --all")
    for q in st["questions"].values():
        if not q["answer"] and (q["to"] == me or (lead and q["to"] in ("leader", "human"))):
            print(f"  question {q['id']} from {q['by']}: {q['text'][:90]}")
    for c in st["challenges"].values():
        if c["open"] and (c["party"] == me or (lead and c["party"] in ("leader", "human"))):
            print(f"  challenge {c['id']} on {c['target']} from {c['by']}: answer with evidence or a change: {c['text'][:80]}")
    for p in st["proposals"].values():
        if not p["decision"] and p["by"] != me and me not in p["votes"]:
            print(f"  vote needed on {p['id']}: {p['text'][:90]}")
    print("  limits: " + "; ".join(f"{n} {(m.get('limit') or 'not reported')[:100]}" for n, m in st["members"].items()
                                  if m["joined"] and not m.get("left")))
    if st.get("claims"):
        print("  claims: " + ", ".join(f"{r}→{c['by']}" for r, c in sorted(st["claims"].items())))
    ledger = board / "LEDGER.md"
    if ledger.exists():
        print("  ledger: " + " | ".join(l.strip()[:80] for l in ledger.read_text(encoding="utf-8").splitlines()[-5:] if l.strip()))
    print("next: check your own usage, `fleet note \"resumed: <next step>\"`, then keep `fleet watch --once` running")


def format_status(cfg: dict, st: dict) -> str:
    lines = [f"== {cfg['title']}  ({st['at']}){'  deadline ' + cfg['deadline'] if cfg['deadline'] else ''}"]
    for n, m in sorted(st["members"].items()):
        last = m["last"][11:16] if m["last"] else "--:--"
        sess = m.get("session")
        s_tag = f" [session:{'alive' if sess.get('alive') else 'dead'}]" if sess is not None else ""
        c_tag = f" holds={','.join(m['claims'])}" if m.get("claims") else ""
        lines.append(f"  {n:<14} {m['status']:<16} task={m['task'] or '-':<10} last={last}{s_tag}{c_tag}  {m['limit'] or ''}".rstrip())
    open_tasks = [t for t in st["tasks"].values() if t["state"] != "done"]
    if open_tasks:
        lines.append("  tasks: " + ", ".join(f"{t['id']}→{t['owner']}:{t['state']}" for t in open_tasks))
    if st.get("claims"):
        lines.append("  claims: " + ", ".join(
            f"{r}→{c['by']}" + (f" ({c['note'][:40]})" if c.get("note") else "") for r, c in sorted(st["claims"].items())))
    for p in st["proposals"].values():
        if not p["decision"]:
            lines.append(f"  open {p['id']} by {p['by']}: {p['text'][:60]}  votes {p['tally']}")
    for al in st["alerts"]:
        lines.append(f"  ! {al}")
    return "\n".join(lines)


def cmd_status(a):
    board = find_board()
    cfg = load_cfg(board)
    interval = max(1, int(getattr(a, "interval", 5) or 5))
    try:
        first = True
        while True:
            sync_pull(board, cfg)
            sess = cached_local_sessions(board, ttl=60.0) if getattr(a, "watch", False) else local_sessions(board)
            st = compute_state(read_messages(board), cfg, sessions=sess)
            st["alerts"] = governance_drift(board, cfg) + check_witness(board) + sync_conflict_alerts(board) + st["alerts"]
            if a.json:
                print(json.dumps(st, indent=2, default=str), flush=True)
            else:
                if getattr(a, "watch", False):
                    if sys.stdout.isatty():
                        sys.stdout.write("\x1b[2J\x1b[H")
                    elif not first:
                        print("---", flush=True)
                print(format_status(cfg, st), flush=True)
                if getattr(a, "watch", False):
                    print(f"(watching every {interval}s — Ctrl+C to stop)", flush=True)
            if not getattr(a, "watch", False):
                return
            first = False
            time.sleep(interval)
    except KeyboardInterrupt:
        return


def mine(st: dict, me: str, is_leader: bool = False) -> set:
    """Ids whose replies `me` must hear: tasks it assigned, proposals it made, questions it asked, challenges it raised
    or must answer. Replies are posted to nobody in particular, so without this the assigner never hears DONE."""
    return ({i for i, x in st["tasks"].items() if x["by"] == me} | {i for i, x in st["proposals"].items() if x["by"] == me}
            | {i for i, x in st["questions"].items() if x["by"] == me}
            | {i for i, x in st["challenges"].items()
               if me in (x["by"], x.get("party")) or (is_leader and x.get("party") in ("leader", "human"))})


def relevant(m: dict, me: str, is_leader: bool = False, owned: set | None = None) -> bool:
    to_me = m["to"] == me or (is_leader and (m["to"] in ("leader", "human") or m["type"] in ("BLOCKED", "LIMIT")))
    mentioned = re.search(rf"(?<![a-z0-9_-])@{re.escape(me)}(?![a-z0-9_-])", m["text"]) is not None
    reply_to_mine = m["type"] in WAKE_REPLIES and m.get("task") in (owned or set())  # ACK/START/HB don't wake the assigner
    return m["from"] != me and (to_me or m["type"] in BROADCAST or mentioned or reply_to_mine)


_WIN_TOAST = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null
$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$n = $t.GetElementsByTagName('text')
$n.Item(0).AppendChild($t.CreateTextNode($env:FLEET_N_TITLE)) > $null
$n.Item(1).AppendChild($t.CreateTextNode($env:FLEET_N_BODY)) > $null
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($t))
"""


def notify(cfg: dict, title: str, body: str) -> None:
    """Desktop notification with the OS's own tools (no packages, nothing leaves the machine). Text is passed through
    environment variables / argv, never spliced into a command. Optional phone push via ntfy.sh if the board opts in."""
    title, body = title[:80], body[:240]
    try:
        if sys.platform == "win32":
            env = {**os.environ, "FLEET_N_TITLE": title, "FLEET_N_BODY": body}
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _WIN_TOAST], env=env,
                           capture_output=True, timeout=15)
        elif sys.platform == "darwin":
            subprocess.run(["osascript", "-e", "on run argv", "-e", "display notification (item 2 of argv) with title "
                            "(item 1 of argv)", "-e", "end run", title, body], capture_output=True, timeout=15)
        elif shutil.which("notify-send"):
            subprocess.run(["notify-send", title, body], capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        pass  # a missed toast must never stop the watcher
    push_phone(title, body)


NOTIFY_FILE = Path.home() / ".fleet" / "notify.json"  # local only: a synced board can never redirect your alerts


def push_phone(title: str, body: str) -> None:
    """Opt-in phone push via ntfy (https://ntfy.sh or your own server), configured ONLY on this machine with
    `fleet notify-setup`. The message text goes to that server."""
    try:
        conf = json.loads(NOTIFY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    from urllib.parse import urlsplit
    import urllib.request
    topic, server = str(conf.get("topic", "")), str(conf.get("server") or "https://ntfy.sh").rstrip("/")
    u = urlsplit(server)
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", topic) or u.scheme != "https" or u.username or u.password \
            or u.query or u.fragment or not u.hostname:
        return

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    try:
        req = urllib.request.Request(f"{server}/{topic}", data=body.encode(),
                                     headers={"Title": clean_field(title).encode("ascii", "replace").decode()})
        urllib.request.build_opener(NoRedirect).open(req, timeout=10).close()
    except (OSError, ValueError):
        pass


def cmd_notify_setup(a):
    """Configure phone push on THIS machine only (never synced)."""
    if a.off:
        NOTIFY_FILE.unlink(missing_ok=True)
        print("fleet: phone push turned off on this machine")
        return
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", a.topic or ""):
        sys.exit("fleet: --topic must be 8-64 letters/digits/-/_ (use a long random name: anyone who knows it can read it)")
    from urllib.parse import urlsplit
    server = (a.server or "https://ntfy.sh").rstrip("/")
    u = urlsplit(server)
    if u.scheme != "https" or u.username or u.password or u.query or u.fragment or not u.hostname:
        sys.exit("fleet: --server must be a plain https://host URL")
    NOTIFY_FILE.parent.mkdir(parents=True, exist_ok=True)
    NOTIFY_FILE.write_text(json.dumps({"topic": a.topic, "server": server}), encoding="utf-8")
    print(f"fleet: phone push on: alerts on this machine go to {server}/{a.topic} (install the ntfy app and subscribe)")


def cmd_watch(a):
    board = find_board()
    cfg = load_cfg(board)
    me = whoami(board)
    msgs = read_messages(board)
    seen = {m["id"] for m in msgs} if not a.all else set()
    hold = next_at(a.not_before) if a.not_before else None  # out of quota until then: collect, wake after the reset
    got = False
    known_alerts = set(compute_state(msgs, cfg)["alerts"])
    print(f"fleet: watching as {me} every {a.interval}s{' with desktop notifications' if a.notify else ''} "
          f"(Ctrl+C to stop)", file=sys.stderr)
    remote_down = False
    while True:
        err = sync_pull(board, cfg)
        if err:
            if not remote_down:
                print(f"fleet: remote unreachable ({err}); keeping watch running and retrying", file=sys.stderr, flush=True)
                remote_down = True
        elif remote_down:
            print("fleet: remote reachable again", file=sys.stderr, flush=True)
            remote_down = False
        msgs = read_messages(board)
        st = compute_state(msgs, cfg)
        new = [m for m in msgs if m["id"] not in seen]
        seen.update(m["id"] for m in new)
        role = (st["members"].get(me, {}).get("info") or {}).get("role")
        owned = mine(st, me, role == "leader")
        hits = [m for m in new if relevant(m, me, role == "leader", owned)]
        for m in hits:
            print(f"{m['t'][11:16]} {m['from']} {m['type']} {m['task']} → {m['to']}: {m['text']}", flush=True)
            if a.notify:
                notify(cfg, f"Fleet · {m['from']} {m['type'].lower()} {m['task'] if m['task'] != '-' else ''}".strip(), m["text"])
        if a.notify and role == "leader":  # the leader also hears every NEW "needs you" alert (missed ACK, idle, ...)
            fresh = [al for al in st["alerts"] if al not in known_alerts]
            for al in fresh[:5]:
                notify(cfg, "Fleet · needs you", al)
            known_alerts = set(st["alerts"])
        got = got or bool(hits)
        if a.once and got and not (hold and dt.datetime.now().astimezone() < hold):
            return  # lets an agent block on `fleet watch --once` and wake when something arrives
        time.sleep(a.interval)


def hhmm_arg(v: str) -> str:
    try:
        dt.time.fromisoformat(v.zfill(5))
        return v
    except ValueError:
        raise argparse.ArgumentTypeError("use HH:MM, e.g. 19:00") from None


def next_at(hhmm: str) -> dt.datetime:
    """The next time the clock shows HH:MM (today, or tomorrow if that has passed)."""
    now = dt.datetime.now().astimezone()
    t = dt.datetime.combine(now.date(), dt.time.fromisoformat(hhmm.zfill(5)), now.tzinfo)
    return t if t > now else t + dt.timedelta(days=1)


def cmd_invite(a):
    board = find_board()
    cfg = load_cfg(board)
    print(invite_text(board, cfg, valid_name(a.name), a.private or cfg["private"]))


def cmd_ui(a):
    if a.demo:
        demo = Path(a.demo).expanduser().resolve()
        demo = demo / "fleet" if (demo / "fleet" / "fleet.json").exists() else demo
        serve_ui(None, {}, a.port, demo, not a.no_open)
        return
    board = find_board()
    serve_ui(board, load_cfg(board), a.port, None, not a.no_open)


def _normalize_subcmd_opts(args: list[str]) -> list[str]:
    """Python 3.9 argparse stops nargs='*'/'+' positionals after an optional flag; lift known options right after the subcommand."""
    sub_opts = {"decide": ("--verdict",), "ask": ("--to",), "challenge": ("--to",)}
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] == "--as" else 1
    if i >= len(args) or args[i] not in sub_opts:
        return args
    opts = sub_opts[args[i]]
    head, rest = args[:i + 1], args[i + 1:]
    lifted, pos, j = [], [], 0
    while j < len(rest):
        tok = rest[j]
        if tok == "--":
            pos.extend(rest[j:])
            break
        if tok in opts and j + 1 < len(rest):
            lifted.extend((tok, rest[j + 1]))
            j += 2
        elif any(tok.startswith(o + "=") for o in opts):
            lifted.append(tok)
            j += 1
        else:
            pos.append(tok)
            j += 1
    return head + lifted + pos


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252; never crash on a symbol
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="fleet", description=f"fleet {VERSION}: serverless multi-laptop coordination")
    ap.add_argument("--as", dest="as_name", help="act as this member (several agents on one laptop); same as FLEET_ME")
    sp = ap.add_subparsers(dest="cmd")

    p = sp.add_parser("init", help="create a board in this repo or shared folder")
    p.add_argument("--dir", default=".")
    p.add_argument("--transport", choices=("git", "folder"))
    p.add_argument("--title")
    p.add_argument("--deadline", help='e.g. "2026-11-28T08:00+05:30"')
    p.add_argument("--private", action="store_true", help="invites hide the skill and tool (members use plain files)")
    p.add_argument("--mode", choices=("fast", "standard", "rigorous"), default="standard",
                   help="fast: fewer gates for small jobs; standard; rigorous: quorum 3 + evidence + model diversity")
    p.set_defaults(fn=cmd_init)

    p = sp.add_parser("join", help="register this machine (hardware is detected)")
    p.add_argument("name")
    p.add_argument("--role")
    p.add_argument("--agent", help='e.g. "Claude Code / Opus"')
    p.add_argument("--limit-resets", dest="limit_resets", help="HH:MM when this agent's usage limit resets")
    p.add_argument("--contact", help="how the human reaches this machine's owner")
    p.add_argument("--reports-to", dest="reports_to", help="this member's manager (hierarchy: tree)")
    p.add_argument("--rank", help="optional seniority label or number, shown on the board")
    p.add_argument("--tier", choices=("cheap", "standard", "premium"),
                   help="model/cost tier for task routing (cheap, standard, premium)")
    p.add_argument("--agent-key", dest="agent_key", help="which agent this identity belongs to (claude-code, codex, "
                   "antigravity, gemini-cli...); detected automatically when possible")
    p.set_defaults(fn=cmd_join)

    p = sp.add_parser("notify-setup", help="opt-in phone push for this machine only (ntfy); never synced")
    p.add_argument("--topic", help="a long random topic name")
    p.add_argument("--server", help="https://your-ntfy-server (default https://ntfy.sh)")
    p.add_argument("--off", action="store_true", help="turn phone push off")
    p.set_defaults(fn=cmd_notify_setup)

    p = sp.add_parser("ask", help="ask a question instead of assuming (to a member, the leader, or the human)")
    p.add_argument("text", nargs="+")
    p.add_argument("--to", help="member name, 'leader' (default) or 'human'")
    p.set_defaults(fn=cmd_ask)

    p = sp.add_parser("answer", help="answer a question (Q-n) or a challenge (C-n) by id")
    p.add_argument("id")
    p.add_argument("text", nargs="+")
    p.set_defaults(fn=cmd_answer)

    p = sp.add_parser("challenge", help="object to a task, proposal, result or plan (the leader's too); stays open until answered")
    p.add_argument("target", help="T-n, P-n, a skill name, or - for the plan")
    p.add_argument("text", nargs="+")
    p.add_argument("--to", help="who must answer (default: the task owner, the proposer, else the leader)")
    p.set_defaults(fn=cmd_challenge)

    p = sp.add_parser("skills", help="share skills across all agents and install them where each agent looks")
    p.add_argument("action", choices=("share", "sync", "list"))
    p.add_argument("path", nargs="?", help="share: the skill folder (with SKILL.md)")
    p.add_argument("--scope", choices=("project", "user"), default="project",
                   help="project: <repo>/.claude/skills + <repo>/.agents/skills (default); user: each agent's home")
    p.add_argument("--agents", default="auto", help="auto | all | comma list of claude-code,codex,antigravity,gemini-cli")
    p.add_argument("--update", action="store_true", help="overwrite skills that are already installed")
    p.add_argument("--yes", action="store_true", help="confirm a --scope user install (the human agreed)")
    p.set_defaults(fn=cmd_skills)

    for typ, needs_task in (("ack", True), ("start", True), ("hb", True), ("done", True), ("blocked", True),
                            ("review", True), ("audit", False), ("limit", False),
                            ("update", False), ("final", False), ("note", False), ("leave", False)):
        p = sp.add_parser(typ, help=f"post {typ.upper()}")
        if needs_task:
            p.add_argument("task")
        p.add_argument("text", nargs="*")
        p.add_argument("--to")
        p.set_defaults(fn=cmd_msg(typ.upper()))

    p = sp.add_parser("vote", help="vote on a proposal")
    p.add_argument("task")
    p.add_argument("choice")
    p.add_argument("text", nargs="*")
    p.set_defaults(fn=cmd_msg("VOTE"))

    p = sp.add_parser("assign", help="create a task file and ASSIGN it")
    p.add_argument("to")
    p.add_argument("title")
    p.add_argument("--id")
    p.add_argument("--cmd")
    p.add_argument("--writes")
    p.add_argument("--due")
    p.add_argument("--why")
    p.add_argument("--done")
    p.add_argument("--next")
    p.set_defaults(fn=cmd_assign)

    p = sp.add_parser("propose", help="propose a change for review and voting")
    p.add_argument("text", nargs="+")
    p.set_defaults(fn=cmd_propose)

    p = sp.add_parser("decide", help="close a proposal (majority unless --verdict)")
    p.add_argument("id")
    p.add_argument("text", nargs="*")
    p.add_argument("--verdict", choices=("accepted", "rejected", "needs-evidence"))
    p.set_defaults(fn=cmd_decide)

    p = sp.add_parser("resume", help="catch-up for a fresh chat: who you are, your work, what waits for you, limits")
    p.set_defaults(fn=cmd_resume)

    p = sp.add_parser("claim", help="lease a shared resource (GPU, port, dev server, path) until released")
    p.add_argument("resource", help="resource id, e.g. gpu:0, port:8787, dev-server, src/train.py")
    p.add_argument("text", nargs="*", help="optional note on why you hold it")
    p.set_defaults(fn=cmd_claim)

    p = sp.add_parser("release", help="release a resource lease you claimed")
    p.add_argument("resource", help="resource id previously claimed")
    p.add_argument("text", nargs="*", help="optional note")
    p.set_defaults(fn=cmd_release)

    p = sp.add_parser("status", help="who is doing what; idle, stale, un-ACKed alerts, active claims")
    p.add_argument("--json", action="store_true")
    p.add_argument("--watch", action="store_true", help="plain-terminal live view (for SSH / rented boxes)")
    p.add_argument("--interval", type=int, default=5, help="seconds between refreshes with --watch (default 5)")
    p.set_defaults(fn=cmd_status)

    p = sp.add_parser("verify", help="check board integrity (governance pin, log prefix witness, git author/deletion audit)")
    p.set_defaults(fn=cmd_verify)

    p = sp.add_parser("watch", help="print new messages for this machine (use --once to block until one arrives)")
    p.add_argument("--interval", type=int, default=60)
    p.add_argument("--once", action="store_true")
    p.add_argument("--all", action="store_true", help="also show messages already on the board")
    p.add_argument("--not-before", metavar="HH:MM", type=hhmm_arg,
                   help="with --once: don't wake before this time (your usage-limit reset); messages wait")
    p.add_argument("--notify", action="store_true", help="desktop notification for every message for you (and, for the "
                   "leader, every new needs-you alert); phone push too if set up with `fleet notify-setup`")
    p.set_defaults(fn=cmd_watch)

    p = sp.add_parser("invite", help="print the text to paste into a member's agent")
    p.add_argument("name")
    p.add_argument("--private", action="store_true", help="no skill or tool names; plain files only")
    p.set_defaults(fn=cmd_invite)

    p = sp.add_parser("ui", help="open the local dashboard (localhost only)")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--demo", help="path to an example board to replay, e.g. examples/hackathon-night")
    p.add_argument("--no-open", action="store_true")
    p.set_defaults(fn=cmd_ui)

    sp.add_parser("help")
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    a = ap.parse_args(_normalize_subcmd_opts(raw_argv))
    if a.as_name:
        as_nm = valid_name(a.as_name)
        if a.cmd not in ("join", "init", "ui", "help", None):
            try:
                b = find_board()
            except SystemExit:
                b = None
            if b is not None:
                me = load_me(b)
                known = set(me["agents"].values()) | ({me["default"]} if me["default"] else set()) | set(me.get("known") or [])
                if known and as_nm not in known:
                    sys.exit(f"fleet: --as {as_nm} is not joined on this machine (known: {', '.join(sorted(known))}); "
                             f"run `fleet join {as_nm}` first (guards against posting in someone else's log)")
        os.environ["FLEET_ME"] = as_nm
    if not getattr(a, "fn", None):
        ap.print_help()
        return
    a.fn(a)


if __name__ == "__main__":
    main()
