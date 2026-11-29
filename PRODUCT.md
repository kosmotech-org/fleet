# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary: people doing coding or other technical work who spread one effort across several machines, AI agents or accounts:
- a team leader running 2–8 laptops, each with its own agent (Claude Code, Codex, Cursor, Gemini CLI) and account;
- a solo person running several accounts or machines of their own;
- teams adding rented cloud boxes.

Broad audiences, such as students or non-developers, should still be able to follow it. The user's point: the advantage
isn't only devices and accounts. **Every person on the team gets involved**, because the board gives each one a clear
role, task and voice (reviews, votes).

**Job, while the fleet runs:**
- know at a glance who is doing what right now;
- see what needs the leader (an unacknowledged task, a silent or idle machine, a usage limit running out, a vote waiting);
- read the recent decisions and results.

## Product Purpose

Fleet coordinates one task across many machines, agents, accounts and people with no server. A git repo or a synced
folder is the board, and each machine appends to its own log. The dashboard (`fleet ui`) is a local, read-only view of
that board. It costs zero AI tokens: it re-reads files every few seconds.

Success means:
- no machine sits idle;
- nothing unverified ships;
- the leader never has to ask "what is everyone doing?".

## Positioning

Other tools pass messages between agents (baton, MCP Agent Mail) or manage sessions on one machine. Fleet adds:
- a leader intake interview;
- planning around each machine's hardware and usage limits;
- no-idle rules (ACK windows, escalation to the human, backlogs);
- peer review with votes and quorum;
- requirement and behaviour audits;
- verification gates.

Fleet is agent-agnostic, needs no server, and has a private mode in which members never see the method.

## Operating Context

- **Live mode is the main use:** open in a browser tab on the leader's laptop beside their code, or on a big second
  monitor as a team status wall.
- **Replay of past runs is secondary:** for retros and demos.
- **Served by `python fleet.py ui` on 127.0.0.1.** It polls `/api/board` every 5 seconds; the board is plain files.
- **Sessions last for hours** (hackathons, sprints) and often run under deadline pressure, late at night.

## Capabilities and Constraints

- Static HTML/CSS/JS in `ui/`, served by the Python standard library. No build step, no npm, no framework.
- Data per machine: name, role, agent, hardware (cpus, RAM, GPU), contact, current task, last seen, limit or reset,
  status (working, idle, stale, offline, not joined).
- Tasks: assigned, acked, running, blocked, done.
- Proposals: reviews, yes/no votes, decision.
- Alerts: idle, stale, ACK overdue, not joined.
- Events: JOIN ASSIGN ACK START HB DONE BLOCKED LIMIT LEAVE CHALLENGE PROPOSE REVIEW VOTE DECIDE AUDIT UPDATE FINAL NOTE.
- Board config: title, deadline, transport.
- Animation through GSAP, the user's standing preference. It must stay purposeful, cheap, and respect reduced motion.
- No continuous heavy rendering.

## Brand Commitments

- **Name: Fleet.** It may be published under the user's software company.
- **Logo:** the hub-and-spokes mark (one central node with three spokes to smaller nodes). The user likes it and it stays.
- **Rejected:** the first dashboard, as "AI slop", "not user friendly", with "the diagram looks bad".

## Evidence on Hand

- `examples/hackathon-night/`: a real 12-hour run (4 machines, 76 events) for demos and screenshots.
- `references/case-study.md`: the real numbers.
- No testimonials, customers or usage metrics exist. Don't invent any.

## Product Principles

1. **Attention first:** what needs the leader is always visible and worded as an action.
2. **People, not just machines:** every row is someone or something doing a job, with a clear next step.
3. **Zero cost to watch:** observing the fleet never spends tokens or heavy CPU.
4. **Truth from the board:** the UI shows only what the logs say, with times.
5. **Calm under pressure:** long late-night sessions need legibility and low noise more than spectacle.

## Accessibility & Inclusion

- WCAG AA contrast in light and dark modes.
- Keyboard-usable.
- Respects `prefers-reduced-motion`.
- Readable at laptop-half-screen width and on a large monitor viewed from a distance.
