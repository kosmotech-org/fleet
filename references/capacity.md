# Capacity: matching work to machines, limits and money

## 1. Profile every machine (from the intake)

| Field | Why it matters |
|---|---|
| Cores, RAM, GPU/VRAM | what it can run, and how many things in parallel |
| Agent + model | how good it is at coding vs review vs research |
| Usage limit left + **reset time** | how much *thinking* it can still do, and when that comes back |
| Human availability | whether someone is there to unblock it |
| Reliability | sleeps, battery, flaky network: never give it the only copy of anything |

Write it into `ROSTER.md`. Re-check limits every loop, because they drain faster than people expect.

## 2. Assignment heuristics

- **Compute-bound work** (training, builds, large test sweeps, rendering) goes to the most cores or the best GPU. It barely uses the agent's limit, because it runs as a background process.
- **Judgement-bound work** (review, audit, debugging, research, writing) goes to a capable agent with plenty of limit left. Slow hardware is fine.
- **Low-limit agent:** short, high-leverage tasks only: second-machine checks, rule audits, reviewing one diff. Never "write module X from scratch".
- **Strong machine with a weak or no agent:** run fixed commands the leader writes out exactly.
- **The leader:** coordination plus a real compute job in the background. A leader that only coordinates is an idle core.
- **Parallel variants beat serial guesses.** When you're unsure which setting is best, run 3–4 variants at once on different machines and let the evidence pick.
- **Kill losers early.** Check variants halfway (smaller sample). Stop clear losers and give their cores to more seeds of the leading variant.

## 3. Usage limits

- Record each agent's **reset time** in the Brief. Plan the heavy thinking for that agent after the reset, and use it before the reset for cheap checks.
- When a member posts `LIMIT` (or goes quiet near its limit), move its long task to another machine. Give it something it can finish in a few messages.
- **Batch instructions:** one complete task file with exact commands costs a low-limit agent far less than ten back-and-forth messages.
- **Don't spend limits on polling:** background waits and file checks cost nothing; agent turns cost limit.

## 4. Paid / rented compute safety

Rent when the work is compute-bound, parallel, and the gain is worth the money. Example from the source run: a 128-core box ran 20-seed evaluations in 2–4 minutes that took a laptop 30+.

Checklist, every time:

1. **Human approves** the exact offer and price. A different offer, even a cheaper one, needs a new yes.
2. **One create call.** Some provider CLIs report failure but still create the machine. After any create, **list instances** before retrying, and destroy duplicates at once.
3. **A tested auto-destroy timer**, started immediately and set before the deadline. Make sure the destroy command is non-interactive: some CLIs prompt `y/N` and silently abort without input.
4. **No credentials on the box.** Send code as a `git bundle` or a public clone, weights or data by `scp`. Provider API keys and git tokens stay on the leader.
5. **Check the environment is real:** large files tracked with LFS arrive as pointer files in a bundle or clone, so copy the real files across. Check package versions and that the code imports.
6. **Copy artifacts back continuously** (a loop every few minutes), not at the end. In the source run, the best combat checkpoint was lost because the box was destroyed before its files were copied back.
7. **Watch for self-matching `pkill`:** over `ssh`, `pkill -f <pattern>` matches the ssh command line itself and kills your own session. Put kill commands in a script file, or use a pattern like `[t]rain`.
8. **At wrap-up:** list instances, confirm zero, report the credit spent and left.

## 5. Deadline arithmetic

Plan backwards from the deadline:

```
deadline
- 10-15 min   submission/packaging/visibility
- 10-15 min   fresh-clone validation (+ official checker if any)
- 15-20 min   final held-out exam (once)
- 10-15 min   candidate screen (big sample)
= training/building stops here
```

Post this timeline with clock times in every `UPDATE`. When the deadline moves, recompute it and post again.
