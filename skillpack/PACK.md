# Fleet skill pack: vetted skills each machine should run

Fleet is the coordination layer. These skills make **each agent** do better work inside it.

- **Nothing here is vendored:** each skill is installed from its own upstream, under its own licence.
- **Vetting:** every entry was scanned with `python skillpack/vet.py <folder>` on 2026-11-27, and every flagged line was
  read by hand. Re-run the scan whenever you install or update one. A clean scan is not proof of safety; a flag is a
  reason to read, not proof of malice.

**Token rule:** a skill earns its place only if it saves more tokens or rework than it costs. Skills that load only
on demand cost nothing until used.

## By role

| Skill | Upstream | What it adds to a fleet | Who runs it | Token cost | Vet result (2026-11-27) |
|---|---|---|---|---|---|
| **verification-before-completion** | [obra/superpowers](https://github.com/obra/superpowers) | "no completion claims without fresh evidence": enforces non-negotiable 4 inside each agent | every machine | low, on demand | clean |
| **writing-plans** | [obra/superpowers](https://github.com/obra/superpowers) | turns a task into small steps, each with a check | leader, task owners | low | clean |
| **brainstorming** | [obra/superpowers](https://github.com/obra/superpowers) | structured option-finding before building; optional local visual companion server | leader | medium | **telemetry**, opt out with `SUPERPOWERS_DISABLE_TELEMETRY=1` or `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`; local server binds 127.0.0.1 |
| **grilling / grill-me** | [mattpocock/skills](https://github.com/mattpocock/skills) | interview in rounds with recommended answers: the intake (Phase 0) technique | leader | low | clean |
| **tdd** | [mattpocock/skills](https://github.com/mattpocock/skills) | test-first changes; reviewers get a failing-then-passing test as evidence | code-writing members | low | clean (network flags are docs about mocking) |
| **diagnosing-bugs** | [mattpocock/skills](https://github.com/mattpocock/skills) | root cause before fixes (feedback loop, minimal repro) | anyone handling a BLOCKED | low | clean (one doc flag) |
| **prototype** | [mattpocock/skills](https://github.com/mattpocock/skills) | throwaway prototypes to settle a design question before a PROPOSE | anyone | low | clean |
| **handoff** | [mattpocock/skills](https://github.com/mattpocock/skills) | compact handoff notes: pairs with `LIMIT` handovers when a usage limit runs out | every machine | low | clean |
| **ponytail** | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) (MIT) | smallest complete change; plus ponytail-review / ponytail-audit for peer review | code-writing members, reviewers | **saves** tokens on code tasks | skills clean; the plugin **installs hooks** and keeps a local task ledger in `~/.config/ponytail/` (configurable) |
| **Karpathy guidelines** | [multica-ai/andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills) | state assumptions, surgical changes, verifiable goals | every machine (as an `AGENTS.md`/`CLAUDE.md` block) | ~0, always-on text | not scanned (text only) |
| **impeccable** | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | design direction, critique, audit for any UI the fleet builds | the machine doing UI | high when used | **anonymous telemetry ping**, opt out with `DO_NOT_TRACK=1`; downloads its own helper binary once; network for its catalog |
| **gsap-*** | GSAP official skills ([gsap.com](https://gsap.com)) | correct, performant animation code | UI machine | low | clean (doc links only) |
| **web-design-guidelines** | Vercel | UI review against web interface guidelines | reviewer of UI work | low | clean |
| **playwright-cli** | Microsoft Playwright | drive and screenshot the real app: the "watch it like a user" audit | auditor | medium | 1 HIGH = false positive (a documented CI example using `secrets.GITHUB_TOKEN`) |
| **graphify** | [safishamsi/graphify](https://github.com/safishamsi/graphify) (PyPI `graphifyy`) | a knowledge graph of a large codebase, so agents query it instead of reading files (claims 71.5× fewer tokens per query, self-reported) | machines working in a **large** repo | **up-front build cost**; pays off only on big codebases | not installed here, so **scan before use**. Known: sends document/image contents (not code) to the Anthropic API; `graphify claude install` adds a CLAUDE.md block and a PreToolUse hook |

## How the leader uses the pack

1. **Intake (Phase 0):** ask which agents each machine runs, and which of these skills are already installed.
2. **Before recommending a skill, scan it:** `python skillpack/vet.py <folder>` (or a parent folder of many skills). Read
   every HIGH and MED line yourself.
3. **Recommend by role:**
   - every machine: verification-before-completion, handoff, Karpathy guidelines;
   - code writers: tdd, ponytail;
   - reviewers: ponytail-review, web-design-guidelines;
   - UI work: impeccable, gsap;
   - big repos: graphify, if its privacy terms are acceptable.
4. **Installing is the member's or human's decision.** It changes their agent's behaviour, and some skills add hooks.
   Never install anything on another person's machine without their yes.
5. **Private mode:** don't name skills in private invites. Paste the *practice* as a plain rule instead, for example
   "never say done without showing the command output that proves it".

## Adding a skill to the pack

Open a `PROPOSE` with:
- the upstream link and its licence;
- the `vet.py` output, plus your notes on every flagged line;
- the token cost;
- the job it does in a fleet.

It goes through normal review and voting.

## Added 2026-11-28 (vetted, then installed on the leader laptop)

| Skill / plugin | Upstream · licence | What it adds | Runs code on your machine? | Vet notes |
|---|---|---|---|---|
| **Elephant-Goldfish Model (egm)** | [google/elephant-goldfish-model](https://github.com/google/elephant-goldfish-model) · Apache-2.0 | one long "elephant" session writes a spec (no code); stateless "goldfish" reviewers critique it with fresh context; versions for Claude Code, Codex, Antigravity | no: skills only, no hooks, no MCP | clean where it matters; flagged lines were in its website/tests, not the plugin |
| **unslop** | [MohamedAbdallah-14/unslop](https://github.com/MohamedAbdallah-14/unslop) | strips AI-sounding prose (filler, hedging, stock words), keeps code/URLs | **yes: 2 hooks** (SessionStart, UserPromptSubmit) run small Node scripts | hooks only read/write their own config in `~/.claude` and `~/.config/unslop`; no network, no child processes |
| **lemo-opuscar** | [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) · **MIT AND CC-BY-NC-4.0** | the agent makes short films in 99 code-rendered styles | no hooks/MCP | ⚠ parts are **non-commercial** (CC-BY-NC): don't ship its assets in paid work |
| **rea** | [morluto/rea](https://github.com/morluto/rea) · MIT (installs npm `rea-agents@6.10.1`) | reverse-engineering toolkit (app behaviour down to native binaries) | **yes: an always-on MCP server** (Node) | installed npm package scanned: flagged items were BOM-stripping code and an unused standalone `install.sh` |
| **find-skills** | [vercel-labs/skills](https://github.com/vercel-labs/skills) | search and install skills from the open ecosystem | no | clean (mentions skills.sh) |
| **canvas-design** | anthropics/skills (official) | posters and visual art as PNG/PDF, bundled OFL fonts | no | clean (licence links only) |
| **stack-diagram** | [caru-ini/stack-diagram](https://github.com/caru-ini/stack-diagram) · MIT · bundled here in `skillpack/vendor/stack-diagram` | tech-stack sentence → architecture diagram (HTML/PNG/React) | its scripts run when used | ⚠ `scripts/share.py` **uploads a diagram to stacks.caru.moe**: never run it without the human's OK; `fetch_icons.py` downloads logos |
| **agent-reach** (skill only) | [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) | reading X/Reddit/YouTube/Bilibili… when built-in web tools fail | **no (light install)**: only the skill file; the `agent-reach` CLI is NOT installed | ⚠ the CLI, if installed later, downloads helpers (incl. `uv` via `irm … \| iex`) and can copy a site's login from your Chrome into its own browser: install it only with the human's yes |

Share any of these with every agent in a fleet: `python fleet.py skills share skillpack/vendor/stack-diagram`, then `python fleet.py skills sync` on each agent. Only safe skills are accepted, both ways, with no override: a symlink or any HIGH finding is refused on share AND again on every machine that syncs (the sharer gets a CHALLENGE on the board saying why). `--yes` is needed for installs outside the repo.
