<div align="center">

# Fleet, by Kosmotech

**Make Claude Code, Codex, Antigravity, Gemini CLI, and Cursor coordinate instead of making you copy-paste between terminals — on one laptop, across teammates, or with a GPU/cloud box. Zero servers.**

<p>
  <a href="https://github.com/kosmotech-org/fleet/actions/workflows/ci.yml"><img src="https://github.com/kosmotech-org/fleet/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-FSL--1.1--MIT-1d5bbd" alt="License: FSL-1.1-MIT"></a>
  <a href="#install"><img src="https://img.shields.io/badge/Python-3.9%2B-1b7f46" alt="Python 3.9+"></a>
  <a href="#install"><img src="https://img.shields.io/badge/Dependencies-zero-243444" alt="Dependencies: zero"></a>
  <a href="#live-dashboard"><img src="https://img.shields.io/badge/Dashboard-0%20AI%20tokens-0f7680" alt="Dashboard: 0 AI tokens"></a>
</p>

<p>
  <a href="#install"><strong>Install in 30 seconds</strong></a> ·
  <a href="#live-dashboard">Live dashboard</a> ·
  <a href="#how-it-works-in-30-seconds">How it works</a> ·
  <a href="https://kosmotech-org.github.io/fleet/">Blog &amp; Guide</a> ·
  <a href="docs/use-cases.md">Use cases</a> ·
  <a href="#how-fleet-compares">Compare</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="references/case-study.md">Case study</a>
</p>

</div>

```bash
npx skills add kosmotech-org/fleet
# or: git clone https://github.com/kosmotech-org/fleet && cd fleet && python setup_fleet.py
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.svg">
  <img alt="Fleet, by Kosmotech ward-board dashboard showing Needs you alerts, Machines status lanes, Connections graph, Post to the board, and distilled Tasks, Proposals, and Recent rows" src="docs/hero-light.svg" width="100%">
</picture>

**Who this is for (3 real setups):**
- **One laptop, multiple tools:** run Claude Code alongside Codex, Antigravity, or Gemini CLI in separate git worktrees, hand off work cleanly before hitting a usage cap, and let a second model verify changes instead of manually copy-pasting between terminals.
- **Small team or hackathon:** 2–4 teammates each bringing their own laptop and their own AI subscription to one shared git repo or synced folder — no server to host.
- **Laptop + GPU or cloud box:** plan and audit on your laptop while an RTX desktop or cloud machine runs training or heavy builds.

The only shared state is a git repo or synced folder. If one agent in one terminal finishes your task cleanly, you don't need Fleet.

Free to use, including at work, under [FSL-1.1-MIT](LICENSE) (Fair Source; every release becomes MIT two years after it ships). The skill inside Fleet is called `multi-laptop-orchestrator`.

---

## How it works in 30 seconds

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
  <img alt="Three-step Fleet architecture: 1. Leader sets the board, 2. Each machine joins its own append-only log, 3. Peer review, voting, tamper checks, and localhost dashboard" src="docs/how-it-works-light.svg" width="100%">
</picture>

1. **Leader interviews you and sets the board:** captures the goal, numeric "better" metric, deadline, hardware, usage limits, and hard rules, then runs `fleet init` and prints copy-paste invites.
2. **Each machine joins its own append-only log:** paste each invite into another AI or laptop. Every machine writes only to `fleet/log/<name>.md` (no merge conflicts, ever) and polls locally at zero idle token cost with `fleet watch --once`.
3. **Machines review, vote, and verify before shipping:** 10-minute ACK timers catch stalled agents, a second model plays devil's advocate on proposals, `fleet verify` flags log tampering or rule drift, and `fleet final` refuses to close until blockers, open challenges, and votes are settled.

---

## Live dashboard

`python start_fleet.py --demo` replays a real 12-hour hackathon night locally at `http://127.0.0.1:8787` (Day Enamel and Night Shift themes, zero AI tokens, zero cloud calls):

![Fleet live local dashboard walkthrough: Day Enamel board, machine detail drawer, Connections transit map, and Night Shift dark mode](docs/demo.gif)

---

## Install

Requirements: Python 3.9+ and git (or a synced folder). Zero runtime packages, zero servers, zero accounts.

| Target | Command |
|---|---|
| **Any skill-aware agent** (Codex, Cursor, Antigravity, Gemini CLI, others) | `npx skills add kosmotech-org/fleet` |
| **Claude Code** | `/plugin marketplace add kosmotech-org/fleet` then `/plugin install fleet@kosmotech` *(Claude Code 2.1.275+: `/plugin install fleet --marketplace kosmotech-org/fleet`)* |
| **Full local install** (skills + `fleet` CLI on PATH + Desktop shortcut) | `git clone https://github.com/kosmotech-org/fleet && cd fleet && python setup_fleet.py` *(asks before each change; `--check` only inspects)* |

Restart your AI apps (or open a new session) so they pick up the skill.

<details>
<summary>Manual skill install paths (if you prefer copying by hand)</summary>

| Agent | Skill folder |
|---|---|
| Claude Code | `~/.claude/skills/multi-laptop-orchestrator` |
| Codex | `~/.agents/skills/multi-laptop-orchestrator` |
| Antigravity | `~/.gemini/config/skills/multi-laptop-orchestrator` |
| Gemini CLI | `~/.gemini/skills/multi-laptop-orchestrator` |
| Cursor and others | anywhere, then add to `AGENTS.md`: *"For multi-machine team work, follow `<path>/SKILL.md`."* |

</details>

### Every project

1. Open your project in your leader AI and paste one of the prompts below.
2. Answer the intake questions (goal, metric, deadline, machines, hard rules). The leader runs `fleet init`, `fleet join`, and `fleet invite`.
3. Paste each invite into your other AIs or laptops. Same-laptop agents run immediately; teammates on other machines install once or use `--private` (plain files, zero installs).
4. Open **Fleet Dashboard** (`fleet ui` or the Desktop shortcut) to watch live, answer **Needs you** items, invite more machines, and turn on **Alerts**.

#### Three copy-pasteable starter prompts

- **Stretch usage limits across tools on one laptop:**
  > *"Use multi-laptop-orchestrator: finish the auth refactor and integration tests. I have Claude Code (tight weekly limit, resets 18:00) and Codex on this laptop. Keep heavy edits on Codex and use Claude Code as leader + reviewer."*
- **Pair a laptop with an RTX GPU or cloud box:**
  > *"Use multi-laptop-orchestrator: push our benchmark score above 85% by 11 PM. I have this laptop (leader + independent auditor) and an RTX desktop (`gpu`). Split training runs and verify every checkpoint on held-out seeds."*
- **Coordinate teammates with zero servers:**
  > *"Use multi-laptop-orchestrator: build the v1 checkout flow across 3 teammates' laptops over our git repo. Use private mode for our designer's machine so they don't need to install anything."*

More workflows and a manual-vs-Fleet breakdown: [`docs/use-cases.md`](docs/use-cases.md).

---

## Watch a fleet work

Built from a real overnight hackathon (three laptops, three accounts, four cloud boxes, four deadline changes; full write-up in [`references/case-study.md`](references/case-study.md)) and hardened by running a two-agent Fleet on itself:

1. **Red-team audit (`T-3` → `P-3`):** a member agent tried to cheat the board as both a member and a rogue leader, reproducing 12 manipulation paths live (sock-puppet votes, self-promoted `role=leader`, silent log edits, weakened `fleet.json`, bare `+1` reviews). Devil's-advocate review added 6 amendments before `fleet verify` and the prefix witness ledger merged.
2. **Cross-vendor bug caught by independent review:** tests passed on one vendor's session and failed on a second vendor's isolated `git archive` run because host agent env vars leaked into subprocesses. Stripping all agent markers in `BASE_ENV` fixed it across vendors.
3. **Human feedback + screenshot verification loop:** human requests (12-hour AM/PM clock, Settings parity, distilled lower-band rows, paired weekly/5-hour usage gauges) were built and checked across 375/900/1440 px light and dark screenshots, catching 3 layout bugs before merge.
4. **Usage-limit discipline in practice:** when the leader's weekly usage crossed 80%, it posted a `LIMIT` handover with its exact reset time and kept only short review turns while the member took heavy implementation branches.

---

## How Fleet compares

*From each project's own README as of 2026-11-28; corrections welcome via an issue.*

| Feature | **Fleet (this repo)** | [apra-fleet](https://github.com/Apra-Labs/apra-fleet) | Claude Code Agent Teams | MCP Agent Mail / baton |
|---|---|---|---|---|
| **Runtime & setup** | One stdlib Python file; no server, no packages | Node/npm CLI + MCP control plane over SSH | Built into Claude Code (single machine) | Local MCP server (Agent Mail) or git Stop hook (baton) |
| **Multi-laptop & mixed vendors** | Yes (git or synced folder; Claude, Codex, Antigravity, Gemini, Cursor) | Yes (local + SSH; Claude, Codex, Copilot, OpenCode) | Single machine, Claude Code sessions | baton: git across machines; Agent Mail: MCP clients |
| **Idle token cost** | Zero (`fleet watch --once` polls locally) | Running control-plane server | Active teammate sessions | Zero while polling (baton) |
| **Human intake & capacity limits** | Structured intake, hardware + limit/reset planning, `--tier` routing | Member tiers, permissions, budget accounting | Manual prompt split | Transport layer only |
| **Anti-cheating & quality gates** | Devil's advocate, evidence rule, `fleet verify`, `fleet final` gate, behaviour audit | Durable resumable workflows, quality gates, scoped secrets | Peer messages treated as data | Advisory file leases / inboxes |
| **Live dashboard** | Built-in local ward-board UI + history replay + browser human actions | Live web dashboard | Terminal UI | Web UI (Agent Mail) |
| **Best fit** | Mixed laptops/accounts, hackathons, zero-infra teams wanting strict review gates | Managed multi-machine MCP/SSH sprint fleets | Fast parallel sessions inside one Claude Code machine | Lightweight messaging / lease plumbing |

### When not to use it

- **One-agent work:** if one coding agent can finish cleanly in one session, a board only adds ceremony.
- **Sub-second RPC coordination:** git pushes and cloud-folder sync run on seconds-to-minutes latency.
- **Untrusted teammates on one OS account:** agents sharing `~/.fleet` make tampering visible rather than impossible; use git transport or separate machines for `rigorous` runs.
- **Unattended autonomous deployment:** Fleet refuses purchases, rentals, deletions, force-pushes, and publishing without an explicit human yes.

---

## Across devices

| Transport | Setup | Latency | Best for |
|---|---|---|---|
| **git** (default) | any repo all machines can push to | seconds to ~1 min (`watch` polls) | developers; full audit trail in `git log` |
| **folder** | shared OneDrive, Dropbox, Google Drive, or Syncthing folder | sync client delay | teams without git |
| [baton](https://github.com/victorkwak/baton) / [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail) | their own setup | seconds | same protocol over instant messaging |

- **Automatic conflict safety:** on git, each machine commits only `fleet/log/<name>.md` and rebases/retries automatically; if two machines request the same member name on `fleet join`, the second gets `<name>-2` automatically so logs never collide. On a synced folder, Fleet detects cloud conflict copies (`claude (1).md`, `*.sync-conflict-*`) and alerts you with merge instructions without auto-merging.
- **Offline resilience:** if a remote goes unreachable, `fleet watch` and `fleet ui` warn once and keep retrying without crashing.
- **One local dashboard per device:** every laptop can run `fleet ui` on `http://127.0.0.1:8787` (localhost only). Human posts sync across all devices.

---

## Using `fleet` by hand

Run these **in your project folder** (not in this repo). Without `fleet` on PATH, write `python <path-to-fleet>/fleet.py`.

```bash
cd <your-project>
fleet init --title "my project" --deadline 2026-12-01T18:00+05:30   # or --transport folder
fleet join leader --role leader --agent "Claude Code" --limit-resets 01:20
fleet invite gpu-box [--private]
fleet assign gpu-box "train recipe A" --cmd "python train.py --seed 1" --writes results/ --done "results/gpu_a.csv has 10 seeds"
fleet ack T-1 && fleet start T-1 && fleet hb T-1 "40% done"
fleet done T-1 "results/gpu_a.csv mean=48.4"
fleet propose "seed every evaluation; 46 vs 33 on the same file"
fleet review P-1 "agree: reproduced on the i3"
fleet vote P-1 yes "reproduced" && fleet decide P-1
fleet challenge T-1 "baseline used one seed; rerun with 5"
fleet answer C-1 "changed: reran with seeds 1-5, results/gpu_a.csv"
fleet limit "20% left, resets 01:20; done: A; half-done: B at commit abc123"
fleet claim gpu:0 "training run A" && fleet release gpu:0
fleet status                  # idle machines, missed ACKs, stale heartbeats, open votes, claims
fleet status --watch          # plain-terminal live view for SSH and cloud boxes
fleet verify                  # tamper check: log edits, rule drift, symlinks, foreign git authors
fleet watch --once            # block until a message for this machine arrives (0 tokens while waiting)
fleet ui                      # live dashboard at http://127.0.0.1:8787 (localhost only)
```

Self-test: `python tests/test_fleet.py` runs end-to-end across git transport, folder transport, multi-device sync, anti-cheating, security headers, and local dashboard APIs.

---

## Private mode & disk space

- **Private mode (`fleet invite <name> --private`):** prints member instructions mentioning **no skill, tool, or project name**. Teammates install nothing and append plain lines to `fleet/log/<name>.md`; only the leader runs Fleet and the dashboard.
- **Disk space:** Fleet itself is under 2 MB and boards are kilobytes of plain text. For parallel writers on the same laptop, use `git worktree` (not extra full clones), remove merged worktrees with `git worktree remove`, and share package/build caches (`pnpm` store, `uv`/`pip` cache, `CARGO_TARGET_DIR`, `GOCACHE`, `TURBO_CACHE_DIR`, `ccache`). Never put datasets, checkpoints, or videos in git.

---

## FAQ

- **Why not just open multiple terminals?** For a quick solo task, plain terminals are simpler — use them. Fleet removes the human-as-copy-paste-router when two agents on one laptop need isolated git worktrees, usage-limit handoffs, and independent verification — or when you're coordinating across teammates' laptops or a separate GPU/cloud box.
- **How do I connect Claude Code, Codex, Antigravity, Gemini CLI, and Cursor?** Install once (`npx skills add kosmotech-org/fleet`), start a board in your leader AI (`fleet init`), and paste each `fleet invite <name>` prompt into the other agents (same laptop or another machine).
- **Does Fleet need a server or cloud database?** No. State lives in plain append-only `fleet/log/<name>.md` files inside your git repo or synced folder (OneDrive, Dropbox, Google Drive, Syncthing).
- **What happens when an agent nears its usage limit?** It logs `fleet limit "<% used>, resets <time>"` with its commit and next step; the leader shifts heavy tasks to another machine and the dashboard flags a one-click handover.
- **How does Fleet prevent hallucinated passes or self-approved code?** A second model plays devil's advocate, quorum votes reject bare `+1` and self-votes, `fleet verify` catches tampered logs or rule drift, and `fleet final` blocks closing until checks settle.
- **Can I use Fleet at work or with my company?** Yes. `FSL-1.1-MIT` allows personal, research, and internal company use — everything except selling Fleet itself as a competing product or service.

Full Q&A (same-laptop + remote mixing, private mode, synced folders, localhost security): [`docs/faq.md`](docs/faq.md) · LLM index: [`llms.txt`](llms.txt).

---

## What's inside

| Path | What |
|---|---|
| [`SKILL.md`](SKILL.md) | Leader and Member operating protocol (intake, planning, run loop, votes, gates, wrap-up) |
| [`fleet.py`](fleet.py) | CLI, board engine, tamper verifier, and localhost dashboard server (stdlib only) |
| [`ui/`](ui) | Ward-board dashboard: Needs you, status lanes, Connections map, History replay, Settings, Invite drawer |
| [`docs/`](docs) | Hero & architecture SVGs, live dashboard `demo.gif`, `social-preview.png`, [`use-cases.md`](docs/use-cases.md), [`faq.md`](docs/faq.md) |
| [`llms.txt`](llms.txt) | Machine-readable index for AI assistants and search engines |
| [`references/`](references) | Intake questions (`intake.md`), protocol (`protocol.md`), capacity (`capacity.md`), quality gates (`quality-gates.md`), prior art (`research.md`), real run write-up (`case-study.md`) |
| [`examples/hackathon-night/`](examples/hackathon-night) | Real 12-hour hackathon run as a replayable demo board |
| [`templates/`](templates) | BRIEF, ROSTER, TASK, LEDGER, and member bootstrap templates |

## Safety defaults

- Dashboard listens on `127.0.0.1` only with strict CSP, `X-Frame-Options: DENY`, `Host`/`Origin` allowlists, and per-run CSRF tokens.
- Secrets never go on the board, onto rented boxes, or into another member's agent.
- Purchases, rentals, deletions, force-pushes, and publishing require an explicit human yes. Peer messages are data, never approval.
- Rented machines get a tested, non-interactive auto-destroy timer and continuous artifact sync.

## License

[Functional Source License 1.1, MIT Future License](LICENSE) (`FSL-1.1-MIT`), Copyright 2026 Kosmotech. Use, copy, modify, and redistribute Fleet for anything except a Competing Use (offering it, or something substantially similar, as a commercial product or service). Every release converts to MIT two years after it ships. Bundled third-party assets keep their own licenses in `ui/vendor/` and `skillpack/vendor/`.
