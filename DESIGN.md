---
name: Fleet
description: A local, read-only ward board for a fleet of machines and agents, with a transit map of who talks to whom.
colors:
  steel-rail: "#243444"
  rail-ink: "#f4f5f1"
  rail-muted: "#b9c4cf"
  marker-blue: "#1d5bbd"
  working-green: "#1b7f46"
  needs-you-red: "#c4372c"
  near-limit-amber: "#96600a"
  amber-magnet: "#e2a21b"
  away-grey: "#7c858e"
  red-wash: "#fbeeec"
  amber-wash: "#fbf4e4"
  wall: "#e6e8e2"
  enamel-board: "#f7f7f3"
  enamel-shade: "#efefe9"
  board-ink: "#1b1f24"
  muted-ink: "#4f5a66"
  ruled-line: "#c9ccc3"
  ruled-line-strong: "#9aa1a8"
  transit-line-0: "#1d5bbd"
  transit-line-1: "#7a3fb8"
  transit-line-2: "#0f7680"
  transit-line-3: "#b0346f"
  transit-line-4: "#4b4fc4"
  transit-line-5: "#8a5a2b"
  transit-line-6: "#2f6f9f"
  transit-line-7: "#8e3f8e"
  night-wall: "#0c1117"
  night-enamel: "#141b23"
  night-enamel-shade: "#18212b"
  night-rail: "#172b40"
  night-rail-ink: "#eef2f5"
  night-rail-muted: "#9fb0c0"
  night-ink: "#e9eef3"
  night-muted: "#a4b0bc"
  night-rule: "#2a3542"
  night-rule-strong: "#3d4a59"
  night-blue: "#7fb0ff"
  night-green: "#4fd08c"
  night-amber: "#f2bd55"
  night-red: "#ff7a6e"
  night-red-fill: "#b3332a"
  night-green-fill: "#1d7a47"
  night-grey: "#8c96a1"
  night-btn: "#2f5a86"
typography:
  title:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 700
    lineHeight: 1.2
  headline:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 700
    lineHeight: 1.2
  body:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  body-small:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  caption:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.2
  micro:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.3
  numeric:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 700
    fontFeature: "tnum"
rounded:
  sm: "3px"
  pill: "11px"
  magnet: "50%"
spacing:
  cell-gap: "3px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  panel-x: "20px"
  gap: "24px"
  gutter: "28px"
components:
  button-primary:
    backgroundColor: "{colors.steel-rail}"
    textColor: "{colors.rail-ink}"
    typography: "{typography.caption}"
    rounded: "{rounded.sm}"
    padding: "7px 12px"
    height: "34px"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.board-ink}"
    typography: "{typography.caption}"
    rounded: "{rounded.sm}"
    padding: "7px 12px"
    height: "34px"
  button-ghost-hover:
    backgroundColor: "{colors.enamel-shade}"
  rail-tab:
    backgroundColor: "transparent"
    textColor: "{colors.rail-muted}"
    typography: "{typography.body-small}"
    rounded: "{rounded.sm}"
    padding: "9px 14px"
  rail-tab-selected:
    backgroundColor: "{colors.rail-ink}"
    textColor: "{colors.steel-rail}"
  count-pill:
    backgroundColor: "{colors.needs-you-red}"
    textColor: "#ffffff"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0 7px"
    height: "22px"
  count-pill-clear:
    backgroundColor: "{colors.working-green}"
  board-panel:
    backgroundColor: "{colors.enamel-board}"
    textColor: "{colors.board-ink}"
    rounded: "{rounded.sm}"
    padding: "16px 20px"
  needs-head:
    backgroundColor: "{colors.needs-you-red}"
    textColor: "#ffffff"
    typography: "{typography.body}"
    padding: "12px 18px"
  status-magnet:
    backgroundColor: "{colors.away-grey}"
    rounded: "{rounded.magnet}"
    size: "30px"
  talk-cell-latest:
    backgroundColor: "{colors.marker-blue}"
    textColor: "{colors.enamel-board}"
    rounded: "{rounded.sm}"
    height: "34px"
---

# Design System: Fleet

## Overview

**Creative North Star: "The Ward Board and the Transit Map"**

The dashboard is the whiteboard a charge nurse reads at the start of a shift. Every machine is a bed row with a round status magnet, and anything that needs the leader is written in red at the top left as an action to take, never as a passive alert. The board is enamel in a steel frame rail. Marker inks do the work: blue for names, tasks and links; green for working; amber for idle or near a usage limit; red for needs-you; grey for away. One-device-pixel ruled lines are the only ornament. The Connections view switches metaphor on purpose, to a transit diagram: one line per machine, with interchange rings where machines message each other.

It is an Operate surface for long, late sessions, read beside code at half a laptop's width or from across a room on a wall monitor. Density is deliberate. Headings sit close to body size and hierarchy comes from weight, ink and position rather than big type. Calm beats spectacle: motion happens once, when something on the board changes, and never loops. Night shift is a real theme: a slate board with the same inks brightened, not an inverted afterthought.

The first dashboard was rejected as AI slop that was hard to use. That rejection is why this system avoids stat cards, a generic data table and an activity feed as page structure.

**Key Characteristics:**
- Enamel board panels hung on a wall, framed by a steel rail header.
- Five marker inks, each with exactly one meaning.
- Round status magnets are the one raised object; they slide between lanes when a machine's state changes.
- One-device-pixel ruled lines (0.5px on 2x screens) as structure and the only ornament.
- Atkinson Hyperlegible everywhere, with tabular numerals for every time and count.
- Every status carries its proof line: what the log actually says, with a time.

## Colors

A cool enamel-and-steel neutral base that stays quiet, so the five marker inks can carry meaning without competing.

### Primary
- **Steel Rail**: the frame. The sticky header rail, primary buttons, and the selected tab's text. Night: `#172b40` for the rail and `#2f5a86` for primary buttons.
- **Rail Ink** and **Rail Muted**: text on the steel rail. Rail Ink for the product name, selected tab fill and live values; Rail Muted for the board title, labels and resting tabs. Night: `#eef2f5`, `#9fb0c0`.

### Secondary
- **Marker Blue**: names, task ids, links, the focus ring, and the newest message (the blue hub edge, the blue grid cell). Night: `#7fb0ff`.

### Tertiary (status inks)
- **Working Green**: the working magnet, done verdicts, healthy gauges, and the "all clear" head of Needs you. Night: `#4fd08c`.
- **Needs-You Red**: the needs-you magnet, the Needs you panel head and count, late or blocked text. A darker fill variant (night `#b3332a`) carries white text; text uses the brighter night ink `#ff7a6e`.
- **Near-Limit Amber** (text) and **Amber Magnet** (fill): idle and near a usage limit. The magnet fill is too light for text on enamel, so amber text always uses the darker ink. Night: both `#f2bd55`.
- **Away Grey**: the away magnet and the live dot when disconnected. Not a text colour on enamel (below 4.5:1); away text uses Muted Ink. Night: `#8c96a1`.
- **Red Wash** and **Amber Wash**: faint row backgrounds behind a machine that needs you. Night: `#2a1a1b`, `#2a2316`.

### Neutral
- **Wall**: the room behind the boards (`html` and `body`). Night: `#0c1117`.
- **Enamel Board**: every panel surface, and the knock-out colour around map labels. Night: `#141b23`.
- **Enamel Shade**: wells inside a board (gauge tracks, vote-bar tracks, quiet counts, ghost-button hover). Night: `#18212b`.
- **Board Ink**: all primary text. Night: `#e9eef3`.
- **Muted Ink**: secondary text, column heads, proof lines, times. Night: `#a4b0bc`.
- **Ruled Line** and **Ruled Line Strong**: hairline row rules and panel edges; the strong rule outlines panels, quiet counts and ghost buttons. Night: `#2a3542`, `#3d4a59`.
- **Transit Lines 0–7**: one line ink per machine on the Connections map, chosen to stay clear of the status hues. Night: `#7fb0ff #c39bff #4fc7cf #ff8cc6 #a3a6ff #d9a878 #79b8e6 #e39be3`.

### Named Rules
**The One Ink, One Meaning Rule.** Red means needs-you, green working, amber idle or near-limit, grey away, blue names, links and the latest message. No ink is ever used for decoration, and no status is ever shown by colour alone: a word, a lane or a magnet position carries it too.

**The Transit Inks Stay Off Status Rule.** Map line inks are picked per theme to stay distinguishable from red, green, amber and grey. A new machine colour must pass the same test in both themes.

**The Heat In Ink Rule.** Volume shading (the who-talks-to-whom grid) mixes Board Ink into Enamel, capped at 30% by day and 34% at night, so ink text on the darkest cell stays above 7:1 and 5:1. Blue is reserved for the newest pair.

## Typography

**Display Font:** none. This board has no display tier.
**Body Font:** Atkinson Hyperlegible (with system-ui, sans-serif), self-hosted in `ui/vendor/` at 400, 700 and 400 italic.

**Character:** a typeface designed by the Braille Institute for low-vision readers, chosen because the board is read tired, late and at a distance. Character distinctions (Il1, O0) matter more here than personality.

### Hierarchy
- **Title** (700, 20px, 1.2): the Fleet wordmark in the rail (`by Kosmotech` sits quietly at 12px muted beside it).
- **Headline** (700, 20px, 1.2, -0.015em): panel heads (Needs you, Machines, Connections, Tasks, Proposals, Recent, Settings) and machine names — a clean 1.25× step over 16px body so the board scans from 3 m on a wall monitor.
- **Body** (400, 16px, 1.5): row task titles, last-seen values.
- **Body Small** (400 or 700, 15px): distilled one-line lower-band rows, rail tabs (700).
- **Caption** (400, 14px): hints, proof lines, expanded row details, history sentences; at 700 for button labels.
- **Label** (700, 13px): sub-heads (h3), column and lane heads, counts, task-group heads.
- **Micro** (400, 12px): rail status labels, byline, map counts.
- **Numeric** (700, 16px, tabular): rail status values; every `time` element and count uses tabular numerals.

### Named Rules
**The Readable Wall Scale Rule.** Panel heads and machine names sit at 20px bold over 16px body (1.25×) and 13px sub-heads (1.54×), replacing the earlier flat 15px scale so every section and machine row reads cleanly from across a room.

**The Distilled Lower Band Rule.** Tasks, Proposals and Recent render as one scannable line per item (verb, id, status), expanding inline on click with >=36px touch targets rather than printing multi-line prose walls.

**The Tabular Time Rule.** Times, counts, countdowns and the scrub label always use tabular numerals so live values don't jitter as they tick.

## Layout

A centred page (max 1560px; 24px top, 28px side gutters, 40px bottom) under a sticky 68px steel rail. The Board view is a two-column grid: a fixed 380px Needs you column on the left that spans two rows, and the board on the right. Below the board, the Connections panel, then a three-column lower band (tasks, proposals, recent events). Panels sit 24px apart.

Each machine row is a grid: name and agent, doing-now with proof line, last seen, limit gauge, then four magnet lanes (Needs you, Working, Idle, Away) at 300px. Rows are at least 96px tall with 10px × 20px padding and hairline rules between them.

The Connections panel picks its own form. Up to 8 machines, with at most 3 links between non-leader machines, it draws a hub-and-spoke map: leader in the centre, others on an ellipse. Past that, it switches to a who-talks-to-whom grid: rows send, columns receive, with names in a sticky first column and the grid scrolling sideways on its own.

Responsive steps:
- **≤1180px:** the limit column drops, lanes narrow to 240px, the Connections panel stacks, and the lower band becomes two columns.
- **≤980px (half a laptop):** the rail wraps its tabs onto a full-width second row, everything goes to one column, compact 168px lanes and 24px magnets.
- **≤640px:** lanes are replaced by a state chip (dot + word), rows reflow into two lines, and grid names narrow to 118px.
- **≤560px:** the rail drops the board title and the deadline; the alerts label becomes screen-reader text.

## Elevation & Depth

Hung boards, lifted magnets. Panels hang flat on the wall: a one-pixel inset rule plus a faint, wide ambient shadow so they read as boards on a wall, not cards floating in space. The only object that sits proud of the surface is the status magnet, with a short offset shadow like a real magnet on enamel. Toasts float above everything as the one transient layer.

### Shadow Vocabulary
- **Hung board** (`box-shadow: inset 0 0 0 1px var(--rule-strong), 0 1px 2px rgba(20,26,34,0.06), 0 8px 24px rgba(20,26,34,0.06)`): every panel. Never deeper.
- **Magnet** (`box-shadow: 0 2px 3px rgba(20,26,34,0.28)`; night `0 2px 4px rgba(0,0,0,0.55)`): status magnets, state-chip dots, need-item dots, grid status dots.
- **Toast** (`box-shadow: 0 6px 20px rgba(0,0,0,0.25)`): the copy confirmation toast only.

### Named Rules
**The Only Magnets Lift Rule.** Nothing new gets an offset shadow unless it is a magnet. Depth inside a board comes from Enamel Shade wells and hairlines.

## Shapes

Gently squared corners (3px) on panels, buttons, tabs, grid cells and code chips: an enamel board's cut edge, not a soft card. Round shapes are reserved for things that are round in the metaphor: magnets, status dots, the live dot, transit stations and interchange rings. Counts are 11px-radius pills. Bars (limit gauges, vote bars) are 8px tall with 4px radius. Lines are one device pixel (0.5px at 2dppx), solid for structure and dashed for lane dividers and quiet, never-used hub links.

## Components

### Buttons
Short, flat and squared, like labels stuck to the board.
- **Shape:** gently squared (3px), at least 34px tall, 7px × 12px padding, 14px bold label, optional 16px stroke icon.
- **Primary:** Steel Rail fill with Rail Ink text. Hover brightens by 15%.
- **Ghost:** transparent with a one-pixel Ruled Line Strong inset and Board Ink text; hover fills with Enamel Shade.
- **Focus:** a 2px Marker Blue outline at 2px offset (Rail Ink on the rail).
- **Copy buttons** exist only for strict machine names and task ids, and build quoted shell commands; free board text never goes into one.

### Rail tabs and the alerts bell
- **Tabs:** Board / Connections / History, 15px bold, Rail Muted at rest, Rail Ink on hover with a 6% white wash; the selected tab is a Rail Ink plate with Steel Rail text.
- **Bell:** a ghost button for the rail (18% white outline); pressed, it becomes a Rail Ink plate like a selected tab.

### Count pills
- **Style:** 22px tall, 11px radius, 13px bold. Red fill with white text when something needs you, green when clear, Enamel Shade with a strong-rule outline when quiet.

### Boards (panels)
- **Corner Style:** 3px.
- **Background:** Enamel Board.
- **Shadow Strategy:** Hung board (see Elevation).
- **Internal Padding:** 16–18px vertical, 20px horizontal.
- **Needs you head:** a full-width red band (white text, white count pill with red numerals) that turns green when nothing needs you.

### Status magnet and lanes (signature)
A 30px round magnet (24px at ≤980px) in one of four equal lanes, coloured by state. When a machine's state changes, the magnet slides to its new lane (GSAP, 0.7s, `power3.inOut`) and the row flashes a faint amber wash that fades over 1.4s. With reduced motion it simply appears in place. A magnet near its usage limit gets a 2px amber ring.

### Connections: hub map and who-talks-to-whom grid
- **Hub map:** nodes are filled status circles (26px radius for the leader, 19px for others) with an enamel stroke; edges are Board Ink at 32% opacity, thickness by log of message count; the latest link is solid Marker Blue; unused chain-of-command links are dashed. Labels are knocked out of the lines with an Enamel stroke. A blue dot runs along the newest edge once per new message.
- **Grid:** a real table with a screen-reader caption, row and column headers, and a keyboard-focusable scroll region. Names are coloured by status ink with a magnet dot; row heads also show the state in words. Cells are 36px × 34px with 3px gaps; counts are shaded by volume (The Heat In Ink Rule); zero is a hairline-outlined cell with a faint dot; a machine's own cell is crossed by one ruled diagonal; the newest pair is a Marker Blue cell with Enamel text, and its count pops once when a message arrives.

### Transit map (Connections view)
One 7px round-capped line per machine in its transit ink, stations as Enamel-filled circles with a 3px line-ink stroke (filled solid when done, red-stroked when bad), and interchange rings where two machines exchanged a message. The newest ring swells once when a message arrives.

### Gauges and vote bars
8px tracks in Enamel Shade with a hairline outline. Limit gauges fill green, amber when near the limit. Vote bars split green yes and red no.

## Do's and Don'ts

### Do:
- **Do** give every status a word and a time, not just an ink.
- **Do** keep hierarchy in weight and ink: 13px and 15px bold heads over 16px body.
- **Do** use one-device-pixel rules (`--hair`) for every line and edge.
- **Do** animate once per real change with GSAP, and skip the motion entirely under `prefers-reduced-motion`.
- **Do** check every new ink and fill in both day and night themes, at 4.5:1 or better for text.
- **Do** load nothing from the network: fonts and GSAP are self-hosted in `ui/vendor/`.

### Don't:
- **Don't** add stat cards, hero metrics, or a generic activity feed as page structure.
- **Don't** use an ink for decoration, or reuse a status ink for a second meaning.
- **Don't** give anything but a magnet an offset shadow.
- **Don't** run continuous or looping animation; the board is watched for hours.
- **Don't** use repeating stripes or patterned fills; one ruled line says enough.
- **Don't** use Away Grey or the amber magnet fill as text on Enamel; they fail contrast.
