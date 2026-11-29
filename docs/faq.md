# Fleet FAQ

Direct answers to common questions about installing, running, and trusting **Fleet, by Kosmotech** (`multi-laptop-orchestrator`).

---

### Why not just open multiple terminals?

If two terminals on one laptop work fine for a quick solo task, stick with plain terminals. Fleet is for when you are tired of acting as the human copy-paste router across mixed tools (Claude Code + Codex/Gemini on the same laptop with separate git worktrees, usage-limit handoffs, and independent verification), or when work spans multiple people's laptops or a separate GPU/cloud box where local terminals cannot bridge machines.

### How do I connect Claude Code, Codex, Antigravity, Gemini CLI, and Cursor?

Install the skill once (`npx skills add kosmotech-org/fleet`, or `/plugin marketplace add kosmotech-org/fleet` in Claude Code). Open your project in your leader AI and say: *"use multi-laptop-orchestrator: build X, I have 3 laptops."* The leader runs `fleet init`, prints a copy-paste invite for each machine (`fleet invite <name>`), and each other AI joins the shared git repo or synced folder.

### How do I coordinate multiple AI coding agents without a server or cloud database?

Fleet uses a plain folder (`fleet/`) inside a git repo or synced cloud folder (`OneDrive`, `Dropbox`, `Google Drive`, `Syncthing`) as the shared board. Each machine writes only to its own append-only file (`fleet/log/<name>.md`), so machines never overwrite each other and there is no server to host, pay for, or secure.

### How do I keep working when Claude Code or Codex hits its usage limit?

When an agent joins, it records its reset window (`--limit-resets`) and tier (`--tier`). When usage gets tight, it posts `fleet limit "80% used, resets 17:30; done: ...; next: ..."` so the leader shifts heavy coding to another machine or vendor and keeps the tight-limit agent on short review turns. The local dashboard highlights the limit gauge and gives a one-click handover prompt.

### Can I run multiple AI agents on one laptop and also combine them with remote devices?

Yes. On one laptop, each agent runs in its own `git worktree` and gets its own member identity (`fleet join <name>`). Remote laptops or SSH/GPU boxes join the same git repo or synced folder and appear on the same ward-board dashboard. If two machines request the same name, `fleet join` auto-assigns `<name>-2` so logs never collide.

### Does Fleet work without Git (using OneDrive, Dropbox, Google Drive, or Syncthing)?

Yes. Initialize with `fleet init --transport folder` inside a shared synced folder. Because every machine appends only to its own `fleet/log/<name>.md`, normal sync never conflicts. If a cloud sync client creates a conflict copy (`name (1).md` or `*.sync-conflict-*`), Fleet detects it and alerts you with clear merge steps instead of silently auto-merging.

### How does Fleet stop AI agents from faking test results or self-approving bad code?

Fleet separates writers from verifiers:
- Proposals and plans require a devil's-advocate review from another machine or model.
- Quorum votes reject self-votes and bare "+1" approvals without concrete evidence.
- `fleet verify` checks append-only witness prefixes, flags silent log edits, detects rule drift in `fleet.json`, and catches symlinks or foreign git authors.
- `fleet final` refuses to close a run while blockers, open challenges, or required votes remain unresolved.

### Does the Fleet dashboard burn AI tokens or expose my project on the network?

No. `fleet ui` is a pure local Python stdlib server that reads your board files every 5 seconds and burns **zero AI tokens**. It binds strictly to `127.0.0.1` (localhost only) with strict CSP headers, `X-Frame-Options: DENY`, `Host`/`Origin` allowlists, and per-run CSRF tokens.

### How do teammates join if they don't want to install Fleet?

Run `fleet invite <name> --private` (or check **Private mode** in the dashboard's **Invite machine** panel). It generates a self-contained prompt that mentions no skill or tool name and requires zero installs — the teammate's AI simply reads the board files and appends plain lines to its own log.

### Can I use Fleet at work or inside my company?

Yes. Fleet is licensed under the **Functional Source License 1.1, MIT Future License (`FSL-1.1-MIT`)**. You can use, modify, and run Fleet freely for personal projects, research, hackathons, and internal company engineering teams. The only restriction is **Competing Use** (offering Fleet, or something substantially similar, as a commercial product or hosted service). Every release converts to standard MIT two years after it ships.
