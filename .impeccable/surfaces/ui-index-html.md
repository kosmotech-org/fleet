---
version: 1
slug: "ui-index-html"
primary_target: "ui/index.html"
related_targets: ["ui/app.js","ui/style.css"]
---

# Fleet Control dashboard (ui/)

Scope: the local dashboard served by `fleet ui`. Mode: Operate. Leader and team look at it beside their code
(half-screen laptop) or on a big shared monitor; live is primary, history replay secondary. Zero tokens: it re-reads
the board files every 5 s and pauses while hidden.

Job: see in seconds what needs me, then who is doing what, then recent decisions. Must scale from 2 to dozens of
machines and to several agents talking on one machine. Must not feel dense/nerdy or cute/toy-like.

## Direction contract
THESIS: The leader is the charge nurse at a ward board: every machine is a bed row with a status magnet, and what
needs the leader is chalked red at the top-left as actions, not alerts. Refuses the category default of stat cards +
table + activity feed.
OWN-WORLD: enamel whiteboard (#f6f6f2) in a steel-blue frame rail (#243444); marker inks do the jobs: blue for names
and tasks, green working, amber near-limit/idle, red needs-you, grey away. Flat round status magnets with a soft
offset shadow. One-device-pixel ruled grid lines are the only ornament. Atkinson Hyperlegible throughout, tabular
numerals for times. Night-shift dark mode: slate board, the same inks brightened. Connections view: transit-diagram
lines (one colour per machine) with interchange rings where machines message each other.
STORY: The leader sees "Needs you · 3" and acts with one click (copy a ready ping, reassign), then scans the board
rows, then checks open votes and recent events; switches to Connections to see who is talking to whom.
FIRST VIEWPORT: steel header rail (logo, board title, live dot + updated time, deadline countdown, view tabs Board /
Connections / History). Left 380px column "Needs you" with action items. Right: the board, one 96px row per machine:
name + agent/hardware, doing-now + proof line, last seen, limit gauge, and four magnet lanes (Needs you, Working,
Idle, Away). Below the fold: tasks by state, proposals with vote bars, recent events as sentences.
FORM: Ward Board (assigned direction, candidate 6 of 7 by resonance), fused with the Transit Diagram challenger as
the Connections view at the user's request (A+B). Raises: one-device-pixel hairlines (centre-rail), whole-row repack
at any machine count (doujin), every status carries its proof line (mono marketing), visible grid as structure
(Crouwel). Signature move: status magnets slide between lanes when a machine's state changes. seed:2fc1ea26a18e17c5
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
