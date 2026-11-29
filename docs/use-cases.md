# Fleet Use Cases & Workflow Comparison

Fleet eliminates manual copy-paste juggling when one coding agent or one laptop isn't enough. Below are the five workflows Fleet is built for, followed by how it compares to coordinating agents by hand.

---

## 1. Stretch AI usage limits across accounts and vendors

**The problem:** Claude Code or Codex hits its 5-hour or weekly usage cap halfway through a feature, leaving you to manually summarize uncommitted code, paste context into a second tool, and hope nothing gets lost.

**With Fleet:**
- Each agent joins with its own `--limit-resets` time and `--tier` (`premium`, `standard`, `cheap`).
- Heavy implementation branches route to the agent with headroom; tight-limit agents take short review or verification turns.
- Before hitting a cap, the agent posts a structured `LIMIT` handover (commit hash, done list, half-done files, reset time). The dashboard surfaces a one-click handover alert in **Needs you**.

---

## 2. Pair a main laptop with a separate GPU box or cloud machine

**The problem:** Your lightweight laptop runs your IDE and planning agent, while an RTX desktop or rented cloud box runs ML training, benchmarks, or heavy test suites. Keeping experiments, seeds, and logs straight across SSH tabs breaks down fast.

**With Fleet:**
- Your laptop runs the **Leader** agent; the GPU box joins as `gpu` and claims the GPU resource (`fleet claim gpu:0`).
- Every run gets an explicit task contract (`--cmd`, `--writes`, `--done` metric), append-only progress heartbeats, and an independent auditor on another laptop checking the raw outputs instead of trusting summaries.
- Rented boxes get an auto-destroy timer and continuous artifact sync before shutdown.

---

## 3. Run multiple AI agents on one laptop — and add another machine later

**The problem:** Running Claude Code, Codex, and Antigravity in three terminals on the same laptop leads to overwritten files, conflicting git commits, and zero peer review.

**With Fleet:**
- Same-laptop agents each get an isolated `git worktree` (saving disk space while preventing file clobbering) and their own `fleet/log/<name>.md` file.
- You can add a second laptop or teammate later on the exact same board via git or a synced folder (`OneDrive`, `Dropbox`, `Google Drive`, `Syncthing`). If two machines pick the same name on `fleet join`, the second gets `<name>-2` automatically.

---

## 4. Stop AI agents from faking passes or rubber-stamping bad plans

**The problem:** A single agent can skip edge cases, weaken tests to make them pass, or silently edit its own checklist. Multi-agent prompts in one chat still share the same blind spots.

**With Fleet:**
- A second model acts as **devil's advocate** on proposals and plans (`fleet challenge`, `fleet review`).
- Bare "+1" approvals and self-votes are rejected; quorum votes require concrete evidence.
- `fleet verify` detects tampered logs, rule drift in `fleet.json`, symlinks, and foreign git authors. `fleet final` refuses to close the run until blockers, open challenges, and votes are settled.

---

## 5. Coordinate a small team without hosting infrastructure or forcing installs

**The problem:** Setting up a shared MCP server, cloud database, auth tokens, and Docker containers just to run a weekend sprint or small company project takes longer than the task itself.

**With Fleet:**
- Zero servers, zero cloud accounts, zero npm/pip runtime dependencies — just one stdlib Python file (`fleet.py`) and a git repo or synced folder.
- Teammates who don't want to install anything can join with `fleet invite <name> --private`: they get plain instructions with zero tool names or installs and simply append lines to their own log file.

---

## Manual multi-terminal workflow vs. Fleet

| Day-to-day task | Manual copy-paste across terminals | Fleet, by Kosmotech |
|---|---|---|
| Splitting a task across 2–4 agents | Copy specs into each chat; repeat context when plans change | Leader interviews you once, writes `BRIEF` + task files, generates copy-paste invites |
| Preventing file & git conflicts | Hope two agents don't edit the same file | Isolated `git worktree` per writer + one append-only `fleet/log/<name>.md` per machine |
| Waiting for another agent to finish | Keep polling chats (burning tokens and attention) | `fleet watch --once` blocks locally at **0 idle tokens**; dashboard chimes on **Needs you** |
| Hitting a Claude/Codex usage limit | Manually write a handoff summary and re-brief another tool | `fleet limit` logs reset time + commit + next step; dashboard flags handover immediately |
| Catching weak tests or hallucinated passes | Re-read every diff yourself | Second model challenges plans, votes require evidence, `fleet verify` audits logs, `fleet final` gates close |
| Checking team status | Flip through 4 terminal tabs + SSH windows | Local ward-board UI (`http://127.0.0.1:8787`) with live lanes, Connections transit map, and History replay |
| Hosting & privacy | N/A | Zero servers; everything stays in your repo or synced folder (`127.0.0.1` UI only) |
