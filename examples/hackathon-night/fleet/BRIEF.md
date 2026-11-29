# Fleet Brief (reconstructed from the real run; names replaced by roles)

- **Task:** train an RL agent that plays unseen DOOM maps (tiers 1–4). Deliverable: a repo with weights that pass the official validator.
- **"Better":** paired, seeded score over the 17-map holdout, with exits weighted by tier. The final pick is made on an untouched exam set.
- **Deadline:** 03:30, moved to 06:30, then 08:00, then 08:30 (IST).
- **Hard rules:**
  - no hand-coded control in the submission;
  - no downloaded weights;
  - secrets never leave the leader;
  - the human approves every rental.
- **Ship rule:**
  - paired Δ ± SE over ≥10 seeds;
  - not worse on any tier;
  - a second machine confirms;
  - the untouched exam is used once;
  - a rollback tag;
  - fresh-clone validation.
