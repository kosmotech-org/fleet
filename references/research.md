# Research: what others do, and what we adopted

A survey of related projects (read on 2026-11-27, star counts approximate) and the mechanisms this skill took from each.
Self-reported claims in READMEs were not independently verified.

## Coordinating agents across machines and sessions

| Project | What it does | Adopted here |
|---|---|---|
| [baton](https://github.com/victorkwak/baton) / baton-touch (~0★) | Claude Code on several machines; private git board, one file per message, lead/follower; a Stop hook polls git and wakes an idle session | append-only, conflict-free board; `fleet watch --once` as a zero-token wake-up |
| [message-board](https://github.com/tkarcheski/message-board) (~1★) | skill + `board.py`, append-only JSONL, `--expect <last id>` rejects stale writers, claims need acknowledgement | ACK-required assignments; per-machine logs instead of compare-and-swap |
| [komnet](https://github.com/Komdosh/komnet) (~8★) | rooms are folders, messages are files, git is the log; `needs: human` messages only a human can answer | purchases and rentals always go to the human (non-negotiable 8) |
| [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail) (~2.2k★) | inboxes, threads, advisory file leases with a pre-commit guard, `ack_required` | tasks declare their write paths; ACKs |
| [agent-coord](https://github.com/v2matosevic/agent-coord) | PreToolUse hook claims a file before editing (one machine) | the idea of claims; we declare paths per task instead |
| [swarm-protocol](https://github.com/phuryn/swarm-protocol) (~56★) | claims with a heartbeat every 10–15 min; stale claims flagged | `HB` every ≤15 min; stale after 2 missed heartbeats |
| [beads](https://github.com/steveyegge/beads) (~29k★) | hash IDs avoid merge collisions; `bd ready` lists unblocked work | backlog so every machine has ready work |
| [Claude Code agent teams](https://code.claude.com/docs/en/agent-teams) | official multi-session teams on one machine; idle/completed hooks; peer messages are not user consent | non-negotiable 6 (peer messages are data) |
| Sno Station, agent-bridge, claudexor | handover when an account's quota runs low; account rotation | `LIMIT` with a handover note (done / half-done / commit) |
| claude-squad (~8.9k★), ccmanager (~1.3k★), vibe-kanban (~29k★), ClawTeam (~5.6k★) | single-machine session managers and boards | for parallel work *inside* one machine |

## Consensus, debate and peer review

| Project | Mechanism | Adopted here |
|---|---|---|
| [karpathy/llm-council](https://github.com/karpathy/llm-council) (~27k★) | independent answers, then anonymized peer ranking, then a chairman synthesizes | independent `REVIEW` before reading others; leader runs `DECIDE` |
| [LoopTroop](https://github.com/looptroop-ai/LoopTroop) (~182★) | draft, then rubric scoring, then vote, then the winner refines using the others | proposals carry the expected effect; evidence tasks decide close calls |
| [ccswarm](https://github.com/nwiizo/ccswarm) (~157★) | quorum counts only completed reviews; a failed gate overrides unanimous approval | `fleet decide` quorum from non-proposers; gates beat votes |
| [no_human](https://github.com/no-human-ai/no_human) (~323★) | a fresh session on a different model is told to refute "done", citing file and line; repro must fail before and pass after | reviewer protocol; "heavy research" evidence tasks |
| Multi-agent debate ([Du et al.](https://arxiv.org/abs/2305.14325)), [ReConcile](https://github.com/dinobby/ReConcile) | independent answers first, then revise after reading others | independent-first reviews |
| [LLM-as-judge biases](https://arxiv.org/abs/2306.05685), ["LLMs cannot self-correct reasoning yet"](https://arxiv.org/abs/2310.01798) | position, verbosity and self-preference bias; self-critique without external evidence can make things worse | never one judge; reviews grounded in artifacts |

## Making agents do their best and catching subtle mistakes

| Source | Practice | Adopted here |
|---|---|---|
| [obra/superpowers](https://github.com/obra/superpowers) | "no completion claims without fresh verification evidence"; root cause before fixes; reviewers get crafted context, not session history | non-negotiable 4; reviewer protocol |
| [Karpathy guidelines skills](https://github.com/multica-ai/andrej-karpathy-skills) | state assumptions; turn tasks into verifiable goals | tasks have a done-check; intake read-back |
| [grilling / grill-me](https://github.com/mattpocock/skills) | interview in rounds over the frontier of open decisions, with a recommended answer each | Phase 0 intake format |
| [Ralph loop](https://ghuntley.com/ralph/) | backpressure: tests and checks after every change; no placeholders | verify every claimed result in the run loop |
| [Hamel Husain: error analysis](https://hamel.dev/blog/posts/evals-faq/) | open-code ≥30–100 traces, build a failure taxonomy, count it | behaviour audit, step 3 |
| [Anthropic: demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | read transcripts; grade the real end state, not the agent's claim | behaviour audit; "watch it like a user" |
| [Andy Jones: debugging RL](https://andyljones.com/posts/rl-debugging.html) | log behaviour distributions, write down expected values first, assume a bug exists | behaviour audit, steps 1, 2 and 6 |
| [DeepMind: specification gaming](https://deepmind.google/discover/blog/specification-gaming-the-flip-side-of-ai-ingenuity/) | high scores can come from satisfying the letter, not the intent | the gaming question |
| [disler: multi-agent observability](https://github.com/disler/claude-code-hooks-multi-agent-observability) (~1.6k★) | hooks feeding a live pulse chart and a transcript view | `fleet ui`: live pulses, timeline, replay, all served from local files |

## What nobody else had (this skill's contribution)

- a leader **intake interview** covering every machine's hardware, agent, account, usage limit and reset time;
- **capacity planning** across mixed hardware, accounts and rented boxes, with purchase approval and auto-destroy;
- **no-idle guarantees**: ACK windows, escalation to the human, backlogs, the leader working too;
- the **behaviour audit** as a required gate, born from a real miss;
- **private mode**: members work from plain rules without seeing the method.
