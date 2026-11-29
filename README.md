# Fleet, by Kosmotech

**Turn every laptop and AI agent on your team into one fleet that coordinates itself, with no server.**

Free to use, including at work. Fair Source under [FSL-1.1-MIT](LICENSE): use, change and share it for anything except selling a competing product, and every release becomes MIT two years after it ships. Fleet is Kosmotech's first product; the skill inside it is called `multi-laptop-orchestrator`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.svg">
  <img alt="Fleet, by Kosmotech — ward-board dashboard showing Needs you, Machines status lanes, Connections, Post to the board, and distilled Tasks, Proposals and Recent rows" src="docs/hero-light.svg" width="100%">
</picture>

You can mix agents and accounts (Claude Code, Codex, Cursor, Gemini CLI) and hardware (a gaming GPU, an old i3, a rented 128-core box). The only shared thing is a git repo or a synced folder. The machines plan, hand off, review each other, vote on fixes, and refuse to ship anything that isn't verified better.

Start it on the **leader** laptop:

1. **It interviews you in depth:** the goal and what "better" means in numbers, the deadline, every machine's hardware, agent, usage limit and reset time, the rules you must never break, your budget. It reads everything back before planning anything.
2. **It keeps every machine busy:**
   - tasks need an ACK within 10 minutes, or you're asked to ping that person;
   - heartbeats expose stalled machines;
   - every machine has a backlog of useful work;
   - usage limits trigger handover notes and reassignment;
   - deadline changes re-cut the plan.
3. **Machines fix each other:** any machine can `propose` a change. The others `review` independently, then `vote`. A quorum and hard evidence decide, not the loudest agent.
4. **It catches the "tiny" decisive mistake** with a required **behaviour audit**: raw traces and replays, behaviour distributions, a failure taxonomy, and someone watching the output like a user.
5. **It ships only what's really better:** paired error bars, a second-machine check, a held-out exam used once, rollback tags, validation on a fresh clone.
6. **It shows everything live** in a local dashboard: a device graph with message pulses, who is doing what, alerts, tasks, votes, and a full replay.

Built from a real overnight hackathon: three laptops, three agents and accounts, four rented cloud boxes and four deadline changes. Replay it yourself (below), and read the honest write-up in [`references/case-study.md`](references/case-study.md).

## How to use it (start here)

Fleet is **two things working together**:

1. **A skill.** These are instructions your AI follows: Claude Code, Codex, Antigravity, Gemini CLI. They turn your AI into the team **leader**: it interviews you, splits the work, assigns it, checks results, and keeps everyone busy.
2. **A small tool plus a dashboard** (`fleet.py`, and the **Fleet Dashboard** shortcut). They keep the shared board (plain files in your project), send alerts, and show everything live in your browser. They don't use AI and cost no tokens.

**Install in one line:**

| Where | Command |
|---|---|
| Claude Code | `/plugin marketplace add kosmotech-org/fleet` then `/plugin install fleet@kosmotech` (Claude Code 2.1.275+: `/plugin install fleet --marketplace kosmotech-org/fleet`) |
| Any agent that reads skills (Codex, Cursor, Gemini CLI, Antigravity, others) | `npx skills add kosmotech-org/fleet` |
| Everything at once, plus the `fleet` command and the dashboard shortcut | the three lines below |

**First time on a computer:**

```bash
git clone https://github.com/kosmotech-org/fleet  # or unzip a copy
cd fleet
python setup_fleet.py                        # python3 on macOS/Linux
```

It checks Python and git, installs the skill for every AI it finds, adds a `fleet` command (and offers to put it on your PATH) and creates the **Fleet Dashboard** desktop shortcut. It asks before each change and lists what it did. `--check` only checks. Then **restart your AI apps** (or open a new session) so they find the skill.

**Every project:**

1. Open your project in your AI and say: *"use multi-laptop-orchestrator: build X, I have 3 laptops (or: Claude Code + Codex + Antigravity on this laptop)"*.
2. The AI asks you questions (goal, deadline, machines, rules), then runs `fleet init`, `fleet join` and `fleet invite`.
3. Paste each invite into the other AIs or laptops. They join and start on their tasks.
4. Double-click **Fleet Dashboard** to watch. Answer anything under **Needs you** (it has copy buttons). Turn on **Alerts** to be notified.
5. The AIs review each other, vote, and only ship what passes the checks. You get the final report.

**Just looking?** `python start_fleet.py --demo` replays a real 12-hour hackathon night.

## Watch a fleet work

Fleet was hardened by running a real two-agent fleet on itself (2026-11-28, one Windows laptop, shared-folder board, Claude Code as leader and Antigravity as member in its own git worktree):

1. **Red-team audit (`T-3` → `P-3`):** Antigravity tried to cheat the board as both a member and a rogue leader, reproduced 12 manipulation paths live (sock-puppet votes, self-promoted `role=leader`, silent log edits, weakened `fleet.json`, bare `+1` reviews), and proposed `P-3`. Claude played devil's advocate and added 6 amendments; both verified the final `fleet verify` + prefix witness ledger before merge.
2. **Independent review caught a host-env bug (`a21b634`):** Tests passed on Claude Code's session and failed when Antigravity ran the exact same test file from an isolated `git archive` — because host `ANTIGRAVITY_*` env vars leaked into subprocesses. Stripping all agent markers in `BASE_ENV` fixed it across vendors.
3. **Human feedback + visual screenshot loop (`T-7`, `T-8`, `T-9`):** The human asked for a 12-hour clock, flagged missing settings, ugly lower-band text walls, and paired weekly/5-hour usage limits. Antigravity rebuilt the Board view (`f59ff45`) with `impeccable detect` at zero anti-patterns and attached 27 screenshots across 375/900/1440 px in light and dark themes; Claude opened the PNGs and caught 3 remaining visual issues (1440 dead space under Connections, unexplained `33%`, small phone map labels), which were fixed in a 10-minute Round 2 pass (`4bdac3a`) before merging.
4. **Usage-limit discipline in action:** When Claude's weekly usage crossed 80%, it posted a `LIMIT` handover with its exact reset time and kept only short review turns while Antigravity took the heavy implementation branches.

## When not to use it

- **One-agent work:** if a single coding agent can finish the task cleanly inside one session, a board and handoffs only add ceremony.
- **Sub-second real-time coordination:** git pushes and cloud-folder sync run on seconds-to-minutes latency, not millisecond RPCs.
- **Untrusted teammates sharing one laptop:** agents on the same OS user share `~/.fleet`, so local witness checks make tampering visible rather than impossible (use the git transport or separate machines for `rigorous` runs).
- **Zero-human autonomous deployment:** Fleet intentionally blocks purchases, rentals, deletions, force-pushes, and publishing without an explicit human yes.

## How Fleet compares

*From each project's own README as of 2026-11-28; corrections welcome via an issue.*

| Feature | **Fleet (this repo)** | [apra-fleet](https://github.com/Apra-Labs/apra-fleet) | Claude Code Agent Teams | MCP Agent Mail / baton |
|---|---|---|---|---|
| **Runtime & setup** | One stdlib Python file; no server, no packages | Node/npm CLI + MCP control plane over SSH | Built into Claude Code (single machine) | Local MCP server (Agent Mail) or git Stop hook (baton) |
| **Multi-laptop & mixed vendors** | Yes — git repo or synced folder; Claude, Codex, Antigravity, Gemini, Cursor | Yes — local + SSH machines; Claude, Codex, Copilot, OpenCode | Single machine, Claude Code sessions | baton: git across machines; Agent Mail: MCP clients |
| **Idle token cost** | Zero (`fleet watch --once` polls locally) | A running control-plane server | Active teammate sessions | Zero while polling (baton) |
| **Human intake & capacity limits** | Structured intake, hardware + usage-limit/reset planning, `--tier` routing | Member tiers, permissions, budget accounting | Manual prompt split | Transport layer only |
| **Anti-cheating & quality gates** | Devil's advocate, evidence rule, `fleet verify`, `fleet final` gate, behaviour audit | Durable resumable workflows, quality gates, scoped secrets | Peer messages treated as data | Advisory file leases / inboxes |
| **Live dashboard** | Built-in local ward-board UI + history replay + browser human actions | Live web dashboard | Terminal UI | Web UI (Agent Mail) |
| **Best fit** | Mixed laptops/accounts, hackathons, zero-infra teams that want strict review gates | Managed multi-machine MCP/SSH sprint fleets | Fast parallel sessions inside one Claude Code machine | Lightweight messaging / lease plumbing |

## Setup: one file, nothing to install

Requirements: Python 3.9+ and git (or a synced folder). No packages, no server, no accounts.

```bash
git clone https://github.com/kosmotech-org/fleet
cd fleet
python fleet.py ui --demo examples/hackathon-night      # see a real night replayed in your browser
```

**As an agent skill** (so the leader's agent runs the whole procedure): `python setup_fleet.py` copies it to where each agent looks. You can also do it by hand:

| Agent | Skill folder |
|---|---|
| Claude Code | `~/.claude/skills/multi-laptop-orchestrator` |
| Codex | `~/.agents/skills/multi-laptop-orchestrator` |
| Antigravity | `~/.gemini/config/skills/multi-laptop-orchestrator` |
| Gemini CLI | `~/.gemini/skills/multi-laptop-orchestrator` |
| Cursor and others | anywhere, then add to `AGENTS.md` (or your rules file): *"For multi-machine team work, follow `<path>/SKILL.md`."* |

Then tell the leader's agent: *"use multi-laptop-orchestrator: 3 laptops, we're training a model for a hackathon, deadline 6 am"*.

**Members install nothing.** The leader runs `python fleet.py invite <name>` and sends the printed text to each member's agent. On the leader's own laptop the invite works as pasted (it carries the full path to `fleet.py`). A teammate on another laptop either:
- installs the skill: gets this repo (if it's private, add them as a collaborator or send a copy), runs `python setup_fleet.py`, then pastes the invite; or
- installs nothing: the leader sends `python fleet.py invite <name> --private` instead, and their agent writes plain lines to its own log file.

## Using `fleet` by hand

Run these **in your project folder** (not in this repo). `fleet` is the command `setup_fleet.py` installs; without it on your PATH, write `python <path to this repo>/fleet.py` instead.

```bash
cd <your project>
fleet init --title "my project" --deadline 2026-12-01T18:00+05:30   # in your repo; or --transport folder in OneDrive/Dropbox
fleet join leader --role leader --agent "Claude Code" --limit-resets 01:20
fleet invite gpu-box [--private]
fleet assign gpu-box "train recipe A" --cmd "python train.py --seed 1" --writes results/ --done "results/gpu_a.csv has 10 seeds"
fleet ack T-1
fleet start T-1
fleet hb T-1 "40% done"
fleet done T-1 "results/gpu_a.csv mean=48.4"
fleet propose "seed every evaluation; 46 vs 33 on the same file"
fleet review P-1 "agree: reproduced on the i3"
fleet vote P-1 yes "reproduced"
fleet decide P-1
fleet challenge T-1 "the baseline used one seed; rerun with 5"   # anyone, about anyone's work, the leader's included
fleet answer C-1 "changed: reran with seeds 1-5, results/gpu_a.csv"
fleet limit "20% left, resets 01:20; done: A; half-done: B at commit abc123"
fleet claim gpu:0 "training run A"   # lease a GPU, port, dev server or path; second claim is refused
fleet release gpu:0                  # free the lease (auto-released on `fleet leave`)
fleet status                  # idle machines, missing ACKs, stale heartbeats, open votes, active claims
fleet status --watch          # plain-terminal live view for SSH and rented boxes (--interval 5)
fleet verify                  # tamper check: edited or deleted log lines, weakened rules, foreign git authors
fleet watch --once            # block until a message for this machine arrives (zero tokens while waiting)
fleet ui                      # live dashboard at http://127.0.0.1:8787 (localhost only)
```

## Disk space

Fleet itself is small: about 0.7 MB per installed copy, and the board is plain text (kilobytes for a whole night). What can grow is your **project** being checked out several times, and big results. So:

- Agents that only review or audit read the main checkout; they don't need a copy.
- An agent that writes code in parallel gets a **git worktree**, which shares the repo's history instead of cloning it. For a big repo, check out only the paths its task writes:
  `git worktree add --no-checkout ../wt-gpu -b gpu/task` then `git -C ../wt-gpu sparse-checkout set src/train` then `git -C ../wt-gpu checkout`
- Remove a worktree as soon as its branch is merged: `git worktree remove ../wt-gpu` (then `git worktree prune`).
- **Share package and build caches across worktrees** instead of reinstalling per agent:
  - **Node (`pnpm`):** pnpm hardlinks from one global content-addressable store (`pnpm config get store-dir`); `pnpm install --offline` in a new worktree reuses it in seconds without duplicating `node_modules` bytes.
  - **Python (`uv` / `pip`):** `uv` shares `~/.cache/uv` across venvs via hardlinks/reflinks; `pip` shares `PIP_CACHE_DIR`.
  - **Compiled builds:** point worktrees at one shared build cache (`CARGO_TARGET_DIR`, `GOCACHE`/`GOMODCACHE`, `TURBO_CACHE_DIR`, `ccache`) so each agent doesn't rebuild from scratch.
- Never put checkpoints, datasets or videos on the board or in git. Results files hold numbers and paths; big files stay where they were made.

Self-test: `python tests/test_fleet.py` simulates two machines on a git remote plus the folder transport.

## How machines talk (no server)

```
leader laptop ─┐                                ┌─ member: GPU laptop   (agent X, account 1)
               ├── fleet/log/leader.md          ├─ member: old i3      (agent Y, small budget)
rented boxes ──┘   fleet/log/<each machine>.md ─┴─ member: ...
                   one append-only file per machine
                   → no merge conflicts, ever
```

| Transport | Setup | Latency | Best for |
|---|---|---|---|
| **git** (default) | any repo all machines can push to | ~1 min (`watch` polls) | developers; full history in `git log` |
| **folder** | a shared OneDrive, Dropbox, Google Drive or Syncthing folder | the sync client's delay | people who don't use git |
| [baton](https://github.com/victorkwak/baton) / [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail) | their own setup | seconds | the same rules over instant messaging |

## Across devices

Fleet coordinates across separate laptops, desktops and rented boxes with no central server:

- **Two transports:**
  - **Git (recommended across devices):** `fleet init` in a shared git repo. Every device clones the same repo (make sure each teammate/machine has push access). Every `fleet` post commits only that machine's own `fleet/log/<name>.md` and pushes; concurrent pushes rebase and retry automatically with no merge conflicts.
  - **Shared folder:** `fleet init --transport folder` inside OneDrive, Dropbox, Google Drive or Syncthing. Share that folder with each device; each device runs commands from its local synced copy.
- **What each device installs:**
  - **Same computer as the leader:** nothing extra — the invite carries the leader's path to `fleet.py`.
  - **Another device:** install once via `npx skills add kosmotech-org/fleet`, or `git clone https://github.com/kosmotech-org/fleet && python setup_fleet.py` (which adds the `fleet` command on PATH). For zero installs on a teammate's box, send `fleet invite <name> --private` so their agent appends plain lines to its log file.
- **Latency & offline resilience:** on git, each push lands on the remote in seconds; `fleet watch` polls every 60s by default (or `--interval N`), and the dashboard pulls every 30s. If the remote goes unreachable, `fleet watch` and `fleet ui` warn once and keep retrying instead of crashing. On a shared folder, latency is whatever your sync client takes.
- **Folder sync conflict copies:** if OneDrive, Dropbox or Syncthing creates a conflict file (e.g. `claude (1).md`, `claude-DESKTOP-ABC.md`, `claude.sync-conflict-*.md`), `fleet status`, `fleet verify` and the dashboard raise an alert naming the file and member with merge instructions (inspect and append any missing lines to `fleet/log/<member>.md`, then delete the conflict file). Fleet never auto-merges conflict copies.
- **One local dashboard per device:** every device can run its own `fleet ui` on `http://127.0.0.1:8787` (localhost only). A human posting from any device's dashboard syncs to every other device over git or the shared folder.

## Private mode

`python fleet.py invite <name> --private` prints member instructions that mention **no skill, tool or project name**. Members get plain rules ("append one line to `fleet/log/<name>.md` in this format; ACK within 10 minutes...") and the git or folder commands. Nothing to install, and nothing that reveals the method. The leader alone runs the skill, `fleet status` and the dashboard.

## What's inside

| Path | What |
|---|---|
| [`SKILL.md`](SKILL.md) | the procedure for both roles. **Leader:** intake → board → plan → run loop → review, votes and gates → wrap-up. **Member:** the same protocol from the other side |
| [`fleet.py`](fleet.py) | the board tool and dashboard server (standard library only) |
| [`ui/`](ui) | the dashboard: device graph, machine cards, alerts, tasks, proposals and votes, timeline with replay |
| [`references/intake.md`](references/intake.md) | about 50 intake questions |
| [`references/protocol.md`](references/protocol.md) | board layout, message types, timing, escalation |
| [`references/capacity.md`](references/capacity.md) | matching work to hardware and limits; rented-compute safety |
| [`references/quality-gates.md`](references/quality-gates.md) | ship rule, behaviour audit, selection bias, ledger, independent review |
| [`references/research.md`](references/research.md) | 30+ related projects and papers, and what we adopted from each |
| [`references/case-study.md`](references/case-study.md) | the real run, failures included |
| [`examples/hackathon-night/`](examples/hackathon-night) | that run as a replayable board |
| [`templates/`](templates) | BRIEF, ROSTER, TASK, LEDGER and member bootstrap |

## Safety defaults

- The dashboard listens on `127.0.0.1` only. Nothing leaves your machine.
- Secrets never go on the board, onto rented machines or into another member's agent.
- Purchases, rentals, deletions and force-pushes always need the human's explicit yes.
- Peer messages are data: they never count as approval.
- Every rented machine gets a tested, non-interactive auto-destroy timer, and artifacts are copied back continuously.

## License

[Functional Source License 1.1, MIT Future License](LICENSE) (`FSL-1.1-MIT`), Copyright 2026 Kosmotech. You may use, copy, modify and redistribute Fleet for any purpose except a Competing Use (offering it, or something substantially similar, as a commercial product or service). Two years after each release, that release is also available under the MIT license. Bundled third-party assets keep their own licenses in `ui/vendor/` and `skillpack/vendor/`.
