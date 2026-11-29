# Requirement coverage and prior-art research

Two leader duties that the source run skipped, and paid for.

## 1. Requirement coverage matrix: every stated requirement gets proven

**What went wrong:** the problem statement listed, for tier 1, "Combat & Survival: aiming, dodging projectiles,
managing health/ammo". The shipped agent switched to its fists on 45% of steps and punched monsters to death. So it
broke a requirement **written in the brief**. Three AI agents ran all night. None checked each stated requirement
against what the agent actually did; everyone watched one averaged score. The human found it by watching a replay.

**The rule:** at intake, the leader turns the problem statement, the rules, the judging rubric and the human's own
"must haves" into `fleet/COVERAGE.md` (`templates/COVERAGE.md`). There is one row per requirement, quoted from the
source:

| Column | What goes in it |
|---|---|
| ID | R-1, R-2… |
| Requirement | the exact words, with their source and section |
| How it's judged | the metric, the test, or the human-visible behaviour that shows it |
| Evidence check | a command or audit that proves it, e.g. "action histogram over 30 replays: fire share when an enemy is visible ≥ 50%" |
| Owner | which machine checks it |
| Status | untested / passing / failing / unknown, plus the latest evidence path and time |

**Rules:**
- Every requirement gets a row, including the "obvious" ones. Obvious is where nobody looks.
- A score going up never closes a row. Only that row's own evidence does.
- The behaviour audit (`quality-gates.md` §6) works through the matrix. Each audit posts `AUDIT R-n passing|failing <evidence>`.
- **Ship gate:** no row may be `failing` or `unknown` at ship time, unless the human waives it on the board with a reason.
- Rows differ in every project: a web app has latency, accessibility and error states; a model has behaviours per
  category; a report has every rubric item. The *method* is fixed. The rows come from **this** brief.

**Example rows from the source run** (as they should have been):

| ID | Requirement (source) | Evidence check | Status at 06:15 |
|---|---|---|---|
| R-3 | "Aiming… managing health/ammo" (EVALUATION.md, tier 1) | share of fire actions with an enemy in view; weapon held per step | **failing**: fist held on 45% of steps |
| R-7 | "multiple locks" (tier 4) | keys picked up per episode on tier-4 maps | failing: 0.38 of 2 |
| R-9 | 1 CPU thread, 5 s per act (rules) | `validate.py` pinned to one core | passing |

## 2. Prior-art research: stand on everything that already exists

Before anyone builds, and again whenever the team gets stuck, one machine (often a low-budget agent, since this
is reading work) runs a **prior-art sweep**:

1. **Search widely:**
   - GitHub (code search, topics, "awesome" lists), whatever the star count;
   - papers (arXiv, Semantic Scholar);
   - official docs and examples;
   - competition or forum write-ups;
   - blog posts;
   - existing skills and prompts.
   Search for the **mechanism**, not only the product name.
2. **Record each find** in `fleet/research/<topic>.md`: the URL, what it does, the ONE thing worth taking, its
   licence, and whether the **rules allow it**. For example, the source run's competition banned downloaded
   pretrained weights, while ideas and code patterns were fine.
3. **Licence check before copying anything:**
   - MIT, BSD or Apache: fine, with attribution kept;
   - GPL or AGPL: only if the project's licence allows it;
   - no licence: ideas only, no code.
4. **Safety check before running anything:**
   - read every script before execution;
   - no `curl | sh`;
   - no install hooks you haven't read;
   - no unknown binaries.
5. **Propose, don't just adopt:** a find that would change the plan goes on the board as `PROPOSE`, with the source
   linked, and gets the normal independent review and vote.
6. **Credit:** adopted code keeps its licence header. The README or `NOTICE` lists the sources.

`references/research.md` is the prior-art sweep this skill ran on itself, and it is the expected depth.
