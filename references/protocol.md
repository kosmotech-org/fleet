# Board protocol

The board is a git repository every machine can push to. It can be a folder inside the project repo or a separate repo. Git provides history, timestamps, authorship and conflict detection for free, and it works across any agents, accounts and operating systems. No server is needed.

If you already use [baton](https://github.com/victorkwak/baton) or [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail) for messaging, keep the **rules** here (ACK, heartbeat, idle, limits, gates) and use that tool as the transport.

## Layout

```
fleet/
  fleet.json      # title, transport (git|folder), deadline, ack/heartbeat minutes, quorum, private
  BRIEF.md        # the Fleet Brief from the intake; changes only through an UPDATE
  log/<name>.md   # ONE append-only file per machine: only that machine ever writes it
  tasks/T-<n>.md  # one file per task (templates/TASK.md), written by whoever assigns it
  results/        # small result files named <member>_<what>_s<seed>.*; large artifacts go to LFS or elsewhere
  LEDGER.md       # verified facts only (leader)
  RETRO.md        # written at wrap-up
```

Why one file per machine: two machines appending to the same file is the classic source of merge conflicts in git, and of
"conflicted copy" files in OneDrive or Dropbox. With per-machine logs, a rebase or a sync only ever *adds* lines to
different files. The board is the merge of all logs, sorted by timestamp (`fleet status`, `fleet ui`).

Clock skew: across machines, order comes from timestamps, and laptop clocks can drift by seconds. That is fine for
coordination, but don't use order to settle a race. Tasks name their owner explicitly, and votes are one per machine
(the latest counts).

## Message types

| Type | Who | Meaning |
|---|---|---|
| `JOIN` | member | I'm here: hardware (auto-detected by `fleet join`), agent, limit reset time, contact |
| `ASSIGN` | leader (or anyone, for review requests) | task T-n goes to member X; `ack_by=HH:MM` |
| `ACK` | owner | I have read T-n and will start it now |
| `START` | anyone | started T-n or `backlog:<item>` |
| `HB` | anyone | heartbeat: still working, with a one-line status and numbers if any |
| `DONE` | owner | T-n finished: result paths and the key numbers |
| `BLOCKED` | anyone | can't continue: the error, and what's needed |
| `LIMIT` | anyone | usage limit getting close: % left, `resets HH:MM`, and a handover note (done / half-done / commit) |
| `LEAVE` | anyone | going offline on purpose (sleep, rented box destroyed); no idle alerts until the next JOIN |
| `CHALLENGE` | anyone | I think result R is wrong: evidence |
| `PROPOSE` | anyone | proposal P-n: a change and its expected effect |
| `REVIEW` | anyone | independent review of P-n (write it before reading the other reviews) |
| `VOTE` | anyone | `yes`, `no` or `abstain` on P-n, with a reason; one per machine, the latest counts |
| `DECIDE` | leader | P-n closed: accepted, rejected or needs-evidence (quorum = votes from machines other than the proposer) |
| `AUDIT` | anyone | behaviour-audit finding from raw outputs, traces or replays |
| `UPDATE` | leader | plan, deadline or goal changed: new timeline and assignments (needs fresh ACKs) |
| `FINAL` | leader | frozen: what shipped, hash, rollback, validation |
| `NOTE` | anyone | anything else worth keeping |

Line format (`fleet` writes it for you; by hand it's one line at the end of your own log):

```
2026-11-27T06:21:00+05:30 | UPDATE | - | - | deadline now 08:00; T-14 -> gpu (ACK by 06:30)
2026-11-27T06:24:10+05:30 | ACK | T-15 | - | starting the second-machine check of candidate c7
2026-11-27T06:41:55+05:30 | DONE | T-15 | - | results/review_c7.csv: c7 -5.1 ± 2.1 vs best over 5 seeds -> FAIL
```

With the git transport, each line is also a commit, `[<from>] <TYPE> <task>: <short>`, so `git log --oneline -- fleet/`
reads as the whole conversation.

## Waking agents without wasting tokens

`fleet watch --once` polls git (or the folder) and exits as soon as a message for this machine arrives. Run it as a
background command, and the agent is re-invoked when it exits. That costs no tokens while waiting, the same idea as
baton's Stop hook. `fleet watch` without `--once` prints messages continuously, for a human's terminal.

## Timing rules (defaults; set them in the Brief)

- **ACK window:** 10 minutes after `ASSIGN`. No ACK means the task isn't assigned: post a reminder, then ask the human to contact the member directly.
- **Heartbeat:** at least every 15 minutes while working. Two missed heartbeats count as idle or stuck: the leader checks in and reassigns if needed.
- **Leader loop:** every 5–10 minutes. Pull, read, ACK check, idle check, limit check, verify, ledger, update the human.
- **Times:** always from `date`, in the timezone the Brief names.

## Claims and conflicts

- Every task lists the **paths it writes**. Two open tasks never share a write path.
- Each machine writes only its own `log/<name>.md`. `fleet` pulls with rebase before every push, and retries on a race.
- Results go to **new** files named `<member>_<what>_<seed>.csv`. Never edit another member's result file.
- Big binaries never go into the board's history unless LFS is set up and in the Brief.

## Idle prevention

Every member has a backlog of always-useful items, listed in `BRIEF.md` and in its task file, ordered by value. For example:

1. More seeds or repeats of the current best, to shrink the error bars.
2. An independent check of the newest claimed result.
3. A robustness test: edge cases, the slowest setup, a fresh clone.
4. An audit or review of the newest change against the rules.
5. Docs or report updates backed by ledger facts.

A member that finishes a task, or is blocked, starts its next backlog item at once and posts `START backlog:<item>`. The leader's own backlog includes the run loop **and** real work.

## Escalation ladder

1. Board reminder (an `ASSIGN` repeat, with `@member`).
2. The human contacts the member directly (chat or phone). The leader asks the human to do this by name.
3. Reassign the task to another machine and tell the original owner on the board.

Board notes alone do not reach busy people. In the source run a member said afterwards that he had "not been assigned any work": three assignments had been committed, none acknowledged, and nobody escalated. The ACK rule plus this ladder prevents that.
