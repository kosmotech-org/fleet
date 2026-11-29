# Case study: one night, three laptops, three agents, rented cloud boxes

This is the real run this skill was distilled from: an overnight reinforcement-learning hackathon (an agent that plays DOOM on unseen maps). The team didn't win. The coordination still turned one person's laptop into a small research lab, and every rule in this skill comes from something that went right or wrong here. Names are replaced by roles.

## The fleet

| Machine | Hardware | Agent / account | Role it ended up with |
|---|---|---|---|
| **Leader** | 16-thread Windows laptop | Claude Code, owner's account | Orchestration plus its own training and evaluation runs |
| **Member A** | Linux laptop, RTX 3050 | its own agent and account | Main trainer: pushed candidate checkpoints to a `candidates` branch |
| **Member B** | Low-end i3 laptop | Claude, **small budget**, reset at 01:20 | Reviewer and independent checker |
| **Cloud** | rented 88–192-core boxes ($0.40–0.51/hr) | none (driven over ssh by the leader) | Parallel training and 20-seed evaluations |

The board was a `CHECKPOINTS.md` file in the project repo, with commit prefixes `[core]`, `[t2]` and `[t3]`. Candidates went to a separate branch, and only validated weights reached `main`.

## What the coordination achieved (numbers)

- **The holdout score climbed every few hours:** random −13.2 → first model 31.2 → v3 40.5 → v8 45.2 → v11 48.4. Each step shipped behind the ship rule, with a rollback tag.
- **The final model (v11) beat the previous best on three separate sets**, using paired seeds:
  - +3.2 ± 1.8 on the holdout;
  - +4.9 ± 1.5 on exam 1;
  - +3.8 ± 2.1 on the untouched exam 2.

  It also produced the first-ever finish of the hardest tier.
- **The shipped model came from Member A.** The leader's own candidate looked equal on the holdout but **failed** the untouched exam (162 vs 184), and the gates caught it. The fleet picked the best work regardless of whose machine produced it.
- **Rented compute cost about $3 in total.** A 20-seed × 17-map evaluation took 2–4 minutes on 88–128 cores, versus 30+ minutes on a laptop. That is what made rigorous gating possible under deadline.
- **Four deadline changes** (03:30 → 06:30 → 08:00 → 08:30): the plan was re-cut and re-posted with clock times each time, and nothing shipped untested.

## Things that went right (keep doing)

1. **Independent checking by a low-budget member.** Member B, on an i3 with a small Claude budget, did reviews and second-machine checks. Its finds:
   - a train/test leak: a "held-out" map was actually a training map, so the unseen-map numbers were inflated;
   - a cross-machine disagreement that exposed an unseeded evaluation;
   - two candidates that passed on one machine and failed on another.

   Member A's own audit found a curriculum setting far beyond what the agent could reach (768 → 256 units).
2. **Pooling across machines.** When the CUDA machine said PASS and the i3 said FAIL, pooling both (10 seed pairs) settled it instead of anyone picking a side.
3. **Untouched exams caught selection bias.** A weight-averaged model looked +3.9 ± 1.0 on the holdout, then scored 156 vs 210 on the exam. It was rolled back within 20 minutes thanks to the tag.
4. **Kill losers early, reassign cores.** At a halfway check, 2 of 3 runs were clearly worse. Their cores went to more seeds of the leading recipe.
5. **The leader also ran workloads.** Training on the leader's laptop produced the strongest round-7 checkpoint of the leader's own runs.
6. **A verified-facts ledger.** The leader's context was summarized several times during the night. The ledger, plus git history, kept decisions consistent and stopped repeated or invented claims.

## Things that went wrong (now rules)

| What happened | Cost | Rule it became |
|---|---|---|
| Member A went roughly an hour without a task he knew about. Three assignments were committed to a file he didn't open, none ACKed, and nobody escalated. He later said he "was not assigned any work". | a GPU idle near the deadline | **ACK window plus escalation ladder** (protocol.md) |
| A change was shipped on one machine's 5 seeds (+7.9). Pooled with the second machine it was +1.8 ± 3.1. | a shipped non-improvement, reverted | **Second-machine gate** |
| The evaluation didn't seed the agent's own sampling: 46 on one machine, 33 on another, for the same file. | an hour of false disagreement | **Seed everything** |
| Timestamps were written from memory, twice wrong. | the team misjudged the time left | **Run `date` before writing a time** |
| A git account-picker popup kept interrupting pushes. | repeated manual clicks | **Pin the credential helper in intake** |
| The provider CLI returned `success: false` but created the instance; a retry created a duplicate. | a second billed box (destroyed in minutes) | **List instances after any create** |
| The destroy command prompted `y/N` and aborts without input, so the auto-destroy timer would have failed silently. | caught before it mattered | **Non-interactive destroy, tested** |
| `pkill -f train` over ssh matched the ssh command itself and killed the install. | a few minutes | **Kill via a script file or `[t]rain`** |
| A rented box was destroyed before its best combat checkpoint was copied back. | that model lost | **Copy artifacts back continuously** |
| The cloud box got a pointer file instead of the real weights (LFS). | a failed first evaluation launch | **Check real files on rented boxes** |

## Honest limits seen

- **Last-minute training rarely wins.** Nine combat-focused runs in the final two hours all improved the targeted skill (hardest-tier survival, +11.5 ± 3.6 score on that tier), but all cost more on the tiers that carried most of the points. The gates correctly kept the earlier model. Big changes need hours, not minutes.
- **Play-time rule tweaks** that fixed an observed bad behaviour still lowered the total score. A behaviour fix is not a score fix.
- **Coordination overhead is real:** the leader spent a large share of its effort on verification and messaging. That's the price of not shipping noise. Budget for it.
