# Quality gates: shipping only what is really better

More machines produce more results, and more chances to fool yourself. These gates kept the source run from shipping several "improvements" that were really noise or overfitting.

## 1. Agree the ship rule before results exist

Default rule. Adapt the metrics, but keep the structure:

> A candidate replaces the current best only if **all** hold:
> 1. **Paired comparison:** same inputs and seeds for both. The mean difference is positive, reported as `Δ ± SE` over at least 10 (ideally 20) paired samples.
> 2. **No regression on what matters most:** for each critical sub-metric (e.g. each difficulty tier), the candidate is not worse beyond noise.
> 3. **Second machine:** an independent member reproduces it on different hardware or with different seeds. If two machines disagree, pool them or run more. Never pick the machine you like.
> 4. **Held-out exam:** the final pick is made on data nobody tuned on, used **once**.
> 5. **Behaviour audit:** raw outputs, traces or replays inspected; no unexplained failure category (section 6).
> 6. **Rollback:** the current best is tagged and backed up outside the repo before the switch.
> 7. **Fresh-clone validation:** the shipped state passes the official checker from a clean clone, not your working copy.

## 2. Make results comparable across machines

- **Fix every random seed**, including the agent's or model's own sampling. In the source run, one model measured 46 on one machine and 33 on another because the agent's action sampling wasn't seeded. After seeding per episode, the "disagreement" disappeared.
- Use the same evaluation script, the same settings and the same data lists. Record the commit hash with each result.
- Name result files `<prefix>_<candidate>_s<seed>.csv`, so any member can recompute the comparison.

## 3. Selection bias is real

Each time you pick the best of many candidates on a test set, that set becomes part of training. In the source run:

| Candidate | On the tuning holdout | On the untouched exam |
|---|---|---|
| Weight-averaged "v9" | +3.9 ± 1.0 (looked best) | 156 vs 210: **much worse** |
| Two other "winners" | better | failed the exam |

Rules:

- Keep a held-out exam set **locked**. Create a new one when the old one has been used.
- Pre-screen on the regular set, take the top 2–3 to the exam once, and ship only what passes both.
- Write in the ledger when each set was used, by whom and for what.

## 4. Small wins count, but only real ones

The human may want every small gain: positions are decided by small margins. Ship small gains **behind the rule**, tag each one, and say so plainly. Example: two small sampling-temperature changes shipped one after another. v7 was +6.3 ± 2.9 on one machine. v8, on top of it, was +2.0 ± 1.6 pooled over 20 seeds on two machines. Each had its own rollback tag.

## 5. Inference-time tweaks need the same gates

Quick knobs (temperatures, masks, thresholds) are tempting near a deadline. In the source run:
- 5 temperature settings: none beat the current one.
- A "use-cooldown" rule: −4.0 ± 1.8 on one model, neutral on another.
- Two weapon rules: each fixed the behaviour they targeted (weapon switches 834 → 96), yet the total score dropped (195 vs 212).

A behaviour fix is not a score fix. Measure the score.

## 6. Behaviour audit: catching the "tiny" decisive mistake

**What went wrong:** in the source run, three AI agents reviewed results all night and every one of them missed this:
- the RL agent pressed weapon-switch on 49% of steps;
- it held its fists 45% of the time;
- it punched monsters instead of shooting them, so it died on the hardest maps.

The human found it in minutes by **watching one replay**. The agents only ever looked at averaged scores.

**The audit** (its sources are in `research.md`):

1. **Expected behaviour first.** Before a run, write down what good behaviour looks like ("mostly shoots when an enemy
   is in view", "no request over 200 ms"). Compare the result against it, not just against the previous score.
2. **Behaviour distributions next to the score:** action histograms, error-type counts, lengths, timings. A
   49% weapon-switch rate is obvious in a histogram and invisible in a mean.
3. **Open-code ≥30 raw traces, replays or outputs** (Hamel Husain's error analysis): one line of notes each, then
   group the notes into a failure taxonomy and count. A few causes usually explain most failures. Fix those first.
4. **The gaming question:** "how could this score be high *without* doing the intended task?" (specification
   gaming).
5. **Watch it like a user:** play the replay, use the app, read the generated output.
6. **Assume there is a bug** until the audit finds none ("Debugging RL", Andy Jones).

Assign the audit to a member as a standing backlog item from the first hour, and again before any approach is scaled
up. Findings go on the board as `AUDIT` lines. A finding that changes the plan becomes a `PROPOSE`.

**A behaviour fix is not a score fix.** Measure the score after every fix (section 5).

## 7. Anti-hallucination ledger

`fleet/LEDGER.md` holds **verified facts only**: `time | fact | evidence path/command | verified by`.

- Write to it only after you have checked the evidence yourself.
- Re-read it before every decision and every update to the human.
- If a ledger fact turns out wrong, strike it through with the correction. Never delete it.
- Run `date` for every timestamp.
- When an agent's context gets summarized or reset, the ledger is how it gets its memory back.

## 8. Independent challenge

Give at least one member the standing task of **trying to prove results wrong**. In the source run, the reviewer member found:
- a train/test leak (a "held-out" map that was actually in training);
- a cross-machine disagreement that exposed an unseeded evaluation.

Another member's audit found a curriculum distance far beyond what the agent could reach.

Those were among the most valuable fixes of the night. Reward `CHALLENGE` posts. Don't defend results by reflex.

- Give the reviewer a **fresh context**: the claim, the diff or commit, and the evidence files. Leave out the author's narrative.
- Tell the reviewer to **refute** the claim, citing file and line or numbers.
- Reviewers commit their findings **before** reading other reviews, so they don't just agree with each other.
- Self-critique without external evidence can make things worse. Ground every review in tool output or artifacts.
