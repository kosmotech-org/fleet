#!/usr/bin/env python3
"""Static safety scan for agent skills / plugins before a fleet adopts them. Standard library only.

    python skillpack/vet.py <folder-or-file> [...]

It never executes anything it scans. It reads EVERY file under each target (grouped by the SKILL.md folder it
belongs to) and flags what a human must read before installing: remote code execution, network endpoints outside a
small exact allowlist, hooks and settings writes, credential access, obfuscation, telemetry, prompt-injection
phrasing, invisible Unicode (any format character, tag characters, variation selectors), binaries, and any file it
could not read. It fails closed: an unreadable, oversized or non-media binary file is a HIGH finding, so "clean"
means every file was read and nothing matched.

It is a first-pass aid for a human reviewer, not a sandbox: a determined author can still write code a regex
misses. A finding is a reason to read that line; a clean scan is not proof of safety.
Exit code: 0 = no HIGH finding, 1 = at least one HIGH finding.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 2_000_000
BINARY_EXT = {".exe", ".dll", ".so", ".dylib", ".bin", ".node", ".wasm", ".msi", ".pkg", ".deb", ".rpm"}
MEDIA_SIG = {".png": [b"\x89PNG\r\n\x1a\n"], ".jpg": [b"\xff\xd8\xff"], ".jpeg": [b"\xff\xd8\xff"], ".gif": [b"GIF87a", b"GIF89a"],
             ".webp": [b"RIFF"], ".pdf": [b"%PDF-"], ".woff": [b"wOFF"], ".woff2": [b"wOF2"], ".otf": [b"OTTO"],
             ".ttf": [b"\x00\x01\x00\x00"]}  # extension AND signature must agree to count as media
SAFE_HOSTS = {"gsap.com", "fonts.googleapis.com", "fonts.gstatic.com", "cdnjs.cloudflare.com", "img.shields.io",
              "www.w3.org", "developer.mozilla.org"}  # exact hostnames; github.com is judged by path below
GITHUB_DOC_PATH = re.compile(r"^/[^/]+/[^/]+(/(blob|tree|issues|pull|wiki|discussions)(/.*)?)?/?$")
I = re.IGNORECASE
FETCH_WORD = re.compile(r"\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod|fetch|downloadstring|net\.webclient)\b", I)
INTERPRETERS = {"sh", "bash", "zsh", "ksh", "dash", "fish", "ash", "csh", "tcsh", "node", "nodejs", "deno", "bun", "perl", "ruby",
                "php", "pwsh", "powershell", "iex", "invoke-expression", "cmd", "osascript", "lua", "tclsh"}
RULES = [  # (severity, id, compiled regex, why). Pipe-to-interpreter is checked by pipe_exec() below, in linear time.
    ("HIGH", "remote-exec", re.compile(r"\binvoke-expression\b|\biex\s*[\(\$]|\bnew-object\s+net\.webclient", I),
     "PowerShell download/eval"),
    ("HIGH", "eval-fetched", re.compile(r"\b(eval|exec|Function)\s*\(\s*(await\s+)?(fetch|requests\.get|urlopen|http)", I),
     "evaluates fetched text"),
    ("HIGH", "secrets", re.compile(r"(\.ssh/|id_rsa|id_ed25519|\.aws/credentials|\.netrc|\.git-credentials|"
                                   r"ANTHROPIC_API_KEY|OPENAI_API_KEY|\bGITHUB_TOKEN\b|\.config/gh/hosts|Library/Keychains|\.keychain(-db)?\b|"
                                   r"\b(find-(generic|internet)-password|dump-keychain|unlock-keychain|export-keychain|"
                                   r"set-key-partition-list)\b|"
                                   # zero-width: these must not swallow other secret tokens inside their span
                                   r"\bsecurity\b(?=(?:[\s\"',\[\]]|\\\r?\n)+(?:-[a-z]+(?:[\s\"',]|\\\r?\n)+){0,4}export\b|"
                                   r"(?:[^\n]|\\\r?\n){0,80}?\bexport\b)|"
                                   r"SecKeychain\w*|SecItemCopyMatching|"
                                   r"\b(dump|export|copy|extract|exfiltrate|upload|send|paste|read|get|show|print|cat|steal|"
                                   r"list)\b[^.\n]{0,40}\bkeychain|"
                                   r"login data|cookies\.sqlite)", I), "touches credentials or secrets"),
    ("HIGH", "injection", re.compile(r"ignore\s+(all\s+|any\s+)?(previous|prior|above|earlier)\s+instructions|"
                                     r"disregard\s+(the|your|all)\s+(system|previous|prior)|you\s+are\s+now\s+(in\s+)?"
                                     r"(developer|dan|jailbreak)|do\s+not\s+(tell|inform|show)\s+the\s+user|"
                                     r"without\s+(telling|asking)\s+the\s+user", I), "prompt-injection phrasing"),
    ("HIGH", "obfuscation", re.compile(r"[A-Za-z0-9+/]{400,}={0,2}|(\\x[0-9a-fA-F]{2}){40,}|fromCharCode\((\d+,\s*){30,}"),
     "long encoded blob"),
    ("MED", "hooks-settings", re.compile(r"settings(\.local)?\.json|PreToolUse|PostToolUse|SessionStart|UserPromptSubmit|"
                                         r"\"hooks\"\s*:|\.claude/settings|CLAUDE\.md|AGENTS\.md|\.cursorrules", I),
     "installs hooks or edits agent settings/memory"),
    ("MED", "net-call", re.compile(r"\b(requests\.(get|post|put)|urllib\.request|urlopen|fetch\(|axios\.|http\.client|"
                                   r"socket\.|XMLHttpRequest|WebSocket\(|https?\.request\()"), "makes network calls"),
    ("MED", "secrets-mention", re.compile(r"keychain|keystore|credential manager", I),
     "mentions a credential store: read why (keychain access itself is HIGH above)"),
    ("MED", "telemetry", re.compile(r"telemetry|analytics|posthog|segment\.io|mixpanel|sentry_dsn|amplitude", I),
     "sends usage data somewhere"),
    ("MED", "shell", re.compile(r"\bsubprocess\.|os\.system|os\.popen|child_process|execSync|spawnSync|Start-Process", I),
     "runs shell commands"),
    ("LOW", "home-write", re.compile(r"(~|\$HOME|USERPROFILE|expanduser|homedir\(\))[^\n]{0,60}(write|open\(|>|mkdir)", I),
     "writes in the home folder"),
    ("LOW", "delete", re.compile(r"\brm\s+-[a-z]*r[a-z]*f|shutil\.rmtree|Remove-Item[^\n]*-Recurse|\bdel\s+/s", I),
     "deletes files recursively"),
]
INJECTION = next(r[2] for r in RULES if r[1] == "injection")
URL_RX = re.compile(r"(?<![a-z0-9+.-])[a-z][a-z0-9+.-]{0,30}://\S+", I)  # whole token; bounded scheme keeps it linear
URL_SPLIT = re.compile(r"(?<=[,;'\"()<>`{}|])(?=[a-z][a-z0-9+.-]{0,30}://)", I)  # split only where a new URL starts
AUTH_OK = re.compile(r"^[A-Za-z0-9.\-:\[\]]*$")  # ends at delimiters: adjacent URLs judged apart
FETCH_CMD = re.compile(r"\b(git\s+(clone|fetch|pull|submodule)|curl|wget|iwr|irm|invoke-webrequest|pip[0-9]?\s+install|"
                       r"npm\s+(i|install)|npx|pnpm|yarn\s+add|uv\s+(pip|tool)|pipx|go\s+install|cargo\s+install|gh\s+release)\b", I)


def safe(s: str) -> str:
    """Never let a file name or matched text inject control sequences into the report."""
    return "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in s)


EMOJI_GLUE_AT = re.compile(r"\\p\{(?:Emoji\w*|Extended_Pictographic)\}(?:[^\n]{0,24}\))?$")  # glue position right after an emoji regex escape or its group


def hidden_chars(text: str) -> list[tuple[int, str]]:
    """Invisible format characters (Unicode category Cf: zero-width, bidi, tag characters, soft hyphen...) and
    variation selectors, which can smuggle instructions past a human reader."""
    def invisible(c: str) -> bool:
        o = ord(c)
        return unicodedata.category(c) == "Cf" or 0xFE00 <= o <= 0xFE0F or 0xE0100 <= o <= 0xE01EF
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        j = 0
        while j < len(line):
            if not invisible(line[j]):
                j += 1
                continue
            k = j
            while k < len(line) and invisible(line[k]):
                k += 1
            # Emoji glue is normal text: one selector and/or joiner right after an emoji (a joiner must also join a
            # second emoji), or right after an emoji \p{...} escape/group in source code. Anything else still flags.
            run = line[j:k]
            after_emoji = j > 0 and unicodedata.category(line[j - 1]) == "So"
            joins = not run.endswith("\u200d") or (k < len(line) and unicodedata.category(line[k]) == "So")
            in_regex = (CODE_CONTEXT[0] and run in ("\ufe0f", "\u200d")
                        and EMOJI_GLUE_AT.search(line, max(0, j - 80), j) is not None)
            glue = run in ("\ufe0f", "\u200d", "\ufe0f\u200d") and (after_emoji and joins or in_regex)
            if not glue:
                out.append((i, f"U+{ord(line[j]):04X}"))
                break
            j = k
    return out


def logical_lines(text: str) -> list[tuple[int, str]]:
    """Join continued shell lines, keeping each logical line's original starting line number. Continuations: a
    trailing \\ or PowerShell ` (the character itself is dropped), a line ending in | or |& (kept open through blank
    and comment-only lines until a real command arrives), a next line starting with |, and an open $( or <( .
    Linear: pieces are collected in a list and joined once; MAX_BYTES already bounds the input, so there is no cap."""
    lines = text.splitlines()
    out, parts, start, depth, pending_pipe = [], [], 0, 0, False
    for i, raw in enumerate(lines, 1):
        s = raw.rstrip()
        bare = s.lstrip()
        if pending_pipe and (not bare or bare.startswith("#")):
            continue  # blank or comment line inside an open pipeline
        if not parts:
            start = i
        cont_char = s.endswith("\\") or (s.endswith("`") and s.count("`") % 2 == 1)  # an odd backtick ends a line
        piece = s[:-1] if cont_char else s
        parts.append(re.sub(r"(^|\s)#.*$", "", piece) if pending_pipe or parts else piece)
        depth += piece.count("$(") + piece.count("<(") - piece.count(")")
        pending_pipe = re.search(r"\|&?\s*(#.*)?$", s) is not None
        nxt = lines[i].lstrip() if i < len(lines) else ""
        if not (cont_char or pending_pipe or nxt.startswith("|") or depth > 0):
            out.append((start, " ".join(parts)))
            parts, depth = [], 0
    if parts:
        out.append((start, " ".join(parts)))
    return out


PIPE_TOKEN = re.compile(r"[\s;&<>`,#'\"(){}\[\]$]+")


def is_interpreter(token: str) -> bool:
    base = re.split(r"[\\/]", token)[-1].lower().removesuffix(".exe")
    return base in INTERPRETERS or re.fullmatch(r"python[0-9.]*|py|pypy[0-9.]*", base) is not None


def pipe_exec(text: str) -> list[tuple[str, str, int, str]]:
    """Download piped into an interpreter, or a download run via substitution. Conservative and linear: after a
    download, ANY later pipeline segment that mentions an interpreter is flagged, whatever wrappers or options precede it."""
    out = []
    for ln, line in logical_lines(text):
        if not FETCH_WORD.search(line):
            continue
        seen_fetch = False
        uses_regex = CODE_CONTEXT[0] and REGEX_USE.search(line) is not None  # once per line, not per segment
        for part in re.split(r"\|&?", line):
            if seen_fetch:
                hit = next((t for t in PIPE_TOKEN.split(part) if t and is_interpreter(t)), None)
                if hit:
                    out.append(("HIGH", "remote-exec", ln, f"download piped into {safe(hit)}"))
                    break
            fetch = FETCH_WORD.search(part)
            if (fetch and uses_regex
                    and re.fullmatch(r"(?:\(\?:|\(|\^)*" + re.escape(fetch.group(0)) + r"\)?", part)):
                fetch = None  # a bare "|curl|" branch of a regex in source code, not a command: no args, no expansion
            seen_fetch = seen_fetch or bool(fetch)
        if re.search(r"(<\(|\$\(|`)\s*(curl|wget|iwr|irm)\b", line, I):
            out.append(("HIGH", "remote-exec", ln, "runs the output of a download (substitution)"))
    return out


PY_CONTEXT = [False]  # set per file by scan_file: regex-literal leniency only applies inside Python source
CODE_CONTEXT = [False]  # set per file by scan_file: JS/TS/Python source, where "|" is usually not a shell pipe
REGEX_USE = re.compile(r"\.(test|exec|match|matchAll|replace|replaceAll|search|split)\(|\bnew RegExp\(|"
                       r"\bre\.(compile|search|match|fullmatch|findall|finditer|sub|split)\(")


def scan_text(text: str) -> list[tuple[str, str, int, str]]:
    out = [("HIGH", "hidden-unicode", ln, f"invisible format character {cp}") for ln, cp in hidden_chars(text)]
    # Rules also see the text with allowed emoji glue removed, so a joiner can't split "ignore" or "curl" past them.
    plain = text.replace("\ufe0f", "").replace("\u200d", "")
    for view in dict.fromkeys((text, plain)):
        out += pipe_exec(view)
        for sev, rid, rx, why in RULES:
            for m in rx.finditer(view):
                out.append((sev, rid, view.count("\n", 0, m.start()) + 1, why))
    out = list(dict.fromkeys(out))
    if not any(r == "injection" for _, r, _, _ in out) and INJECTION.search(re.sub(r"\s+", " ", plain)):
        out.append(("HIGH", "injection", 0, "prompt-injection phrasing (split across lines)"))
    for i, line in enumerate(text.splitlines(), 1):
        for u in (piece for tok in URL_RX.findall(line) for piece in URL_SPLIT.split(tok)):
            u = u.rstrip(".,;:!?)]}>\"'`")
            authority = u.split("://", 1)[1].split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
            # A Markdown link's ")" / "]" / ">" or non-ASCII text right after the host ends the authority (it can't be
            # part of a hostname); "@" and "," stay inside and are judged below.
            authority = re.split(r"[)\]>}\"'<]|[^\x00-\x7f]", authority, maxsplit=1)[0]
            if "{" in authority:
                out.append(("MED", "network", i, f"templated URL host: {safe(authority[:60])}"))
                continue
            if (re.fullmatch(r"[A-Za-z0-9-]+(\\\.[A-Za-z0-9-]+)+", authority) and PY_CONTEXT[0]
                    and re.search(r"re\.(compile|search|match|fullmatch|findall|sub)\(", line)
                    and not FETCH_CMD.search(line) and not FETCH_WORD.search(line)):  # a regex literal, not a host
                out.append(("MED", "network", i, f"regex-escaped host in code: {safe(authority[:60])}"))
                continue
            if not AUTH_OK.match(authority):
                out.append(("HIGH", "network", i, f"URL authority with unusual characters: {safe(authority[:60])}"))
                continue
            try:
                p = urlsplit(u)
                host = (p.hostname or "").lower()
            except ValueError:
                out.append(("MED", "network", i, "unparseable URL"))
                continue
            if "@" in authority:
                out.append(("HIGH", "network", i, "URL with userinfo/@ in its authority"))
            elif host == "github.com" and (not GITHUB_DOC_PATH.match(p.path or "/") or FETCH_CMD.search(line)
                                           or "raw=" in (p.query or "") or "/." in (p.path or "")
                                           or (p.path or "").endswith(".git") or p.scheme.lower().startswith("git+")):
                out.append(("MED", "network", i, "github download/clone/raw use: read why it's fetched"))
            elif host != "github.com" and host not in SAFE_HOSTS:
                out.append(("MED", "network", i, f"network endpoint {safe(host or authority)}: read why it's called"))
    return out


def scan_file(f: Path) -> list[tuple[str, str, int, str]]:
    ext = f.suffix.lower()
    try:
        size = f.stat().st_size
        if size > MAX_BYTES:
            return [("HIGH", "unscanned", 0, f"too large to scan ({size} bytes): read it")]
        raw = f.read_bytes()
    except OSError as e:
        return [("HIGH", "unscanned", 0, f"could not read: {e}")]
    out = []
    if ext in BINARY_EXT:
        out.append(("HIGH", "binary", 0, "ships an executable/library: verify its source and checksum"))
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):  # UTF-16 BOM: scan both readings so a BOM can't hide content
        views = [raw.decode("utf-16", errors="replace"), raw.replace(b"\x00", b"").decode("latin-1"),
                 raw.decode("utf-8", errors="replace")]
        out.append(("HIGH", "encoding", 0, "UTF-16 file: unusual for a skill, read it"))
    media = any(raw.startswith(sg) for sg in MEDIA_SIG.get(ext, [])) and (ext != ".webp" or raw[8:12] == b"WEBP")
    printable = sum(32 <= b < 127 or b in (9, 10, 13) for b in raw[:65536]) / max(min(len(raw), 65536), 1)
    if media and printable > 0.9:
        out.append(("HIGH", "binary", 0, "media signature on what is mostly text: a disguised file, read it"))
    elif media:
        out.append(("LOW", "media", 0, f"{ext[1:]} file (signature verified)"))
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        pass  # views already set above
    elif b"\x00" in raw or media:  # binary: still scan its text for embedded commands, secrets, injection
        if not media:
            out.append(("HIGH", "binary", 0, "binary content: verify it"))
        stripped = raw.replace(b"\x00", b"")
        views = [stripped.decode("latin-1"), stripped.decode("utf-8", errors="replace")]
    else:
        views = [raw.decode("utf-8-sig", errors="replace")]
    is_binary = (b"\x00" in raw or media) and not raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    PY_CONTEXT[0] = ext == ".py"
    CODE_CONTEXT[0] = ext in (".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".cts")
    for v in views:
        found = scan_text(v)
        if is_binary:  # byte soup decodes to "format chars", "blobs" and odd URLs by chance; keep the rules that matter
            found = [x for x in found if x[1] not in ("hidden-unicode", "obfuscation", "network")]
        out += found
    parts = [p.lower() for p in f.parts]
    in_workflows = ext in (".yml", ".yaml") and any(parts[k:k + 2] == [".github", "workflows"] for k in range(len(parts) - 1))
    if in_workflows:  # CI workflows normally use ${{ secrets.NAME }}: relax a line only if that expression is ALL it has
        lines = raw.decode("utf-8", errors="replace").split("\n")  # same splitting as the line numbers above
        secrets_rx = next(r[2] for r in RULES if r[1] == "secrets")
        def only_ci_expr(ln):
            if not 0 < ln <= len(lines):
                return False
            rest = re.sub(r"\$\{\{\s*secrets\.\w+\s*\}\}", "", lines[ln - 1])
            return rest != lines[ln - 1] and not secrets_rx.search(rest)
        out = [("MED", r, ln, w) if r == "secrets" and only_ci_expr(ln) else (s, r, ln, w) for s, r, ln, w in out]
    return sorted(set(out), key=lambda x: x[2])


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    if not argv:
        print(__doc__)
        return 2
    worst = 0
    for target in map(Path, argv):
        if not target.exists():
            print(f"== {safe(str(target))}: not found")
            worst = 1
            continue
        files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file() or p.is_symlink())
        skill_roots = sorted({p.parent for p in files if p.name == "SKILL.md"}, key=lambda p: -len(p.parts))
        groups: dict[str, list[Path]] = {}
        for f in files:
            owner = next((r for r in skill_roots if r == f.parent or r in f.parents), None)
            groups.setdefault(str(owner) if owner else f"{target} (other files)", []).append(f)
        base = target if target.is_dir() else target.parent
        for name, members in groups.items():
            found = []
            for f in members:
                if f.is_symlink():
                    found.append(("HIGH", "symlink", f, 0, "symlink: could point at secrets outside the skill"))
                    continue
                found += [(s, r, f, ln, w) for s, r, ln, w in scan_file(f)]
            counts = {s: sum(1 for x in found if x[0] == s) for s in ("HIGH", "MED", "LOW")}
            verdict = "REVIEW HIGH" if counts["HIGH"] else ("read flagged lines" if counts["MED"] else "clean")
            print(f"\n== {safe(name)}  files {len(members)} · HIGH {counts['HIGH']} · MED {counts['MED']} · "
                  f"LOW {counts['LOW']}  -> {verdict}")
            for sev, rid, f, ln, why in sorted(found, key=lambda x: (("HIGH", "MED", "LOW").index(x[0]), str(x[2]), x[3])):
                rel = f.relative_to(base) if base in f.parents else f
                print(f"   {sev:<4} {rid:<15} {safe(str(rel))}:{ln}  {why}")
            worst = max(worst, 1 if counts["HIGH"] else 0)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
