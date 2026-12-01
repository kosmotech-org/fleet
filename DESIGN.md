# Design: Fleet

The locked system. Every Hallmark run reads this first and screens share it. Change it on purpose; the file is the rule.

## System
- Genre: modern-minimal
- Shape of the first page: app screen
- Theme: Console (deal 2/3 · colourways: `graphite` dark default, `paper` light)
- Axes: dark/grotesk-sans/chromatic-amber · posture: restrained

## Tokens
`ui/tokens.css` is the source of truth. The roles (graphite dark / paper light):
```css
:root {
  --color-paper: oklch(17% 0.008 250);   --color-paper-2: oklch(21% 0.009 250); --color-paper-3: oklch(13.5% 0.007 250);
  --color-ink: oklch(95% 0.005 250);     --color-ink-2: oklch(83% 0.008 250);   --color-muted: oklch(71% 0.01 250);
  --color-rule: oklch(31% 0.01 250);     --color-rule-2: oklch(42% 0.012 250);
  --color-accent: oklch(82% 0.15 80);    --color-accent-ink: oklch(18% 0.04 75); --color-focus: oklch(82% 0.15 80);
  --color-cool: oklch(77% 0.12 245);     --color-ok: oklch(76% 0.15 150);        --color-bad: oklch(70% 0.17 25);
  --font-display: "Atkinson Hyperlegible", ui-sans-serif, system-ui, sans-serif;
  --font-body: var(--font-display);
  --font-outlier: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --radius-card: 10px; --radius-pill: 6px; --rule-hair: 1px; --shadow-card: none;
}
```
The 4px spacing scale, fixed app type scale, easings, durations, z-index layers, and light `paper` overrides live in `ui/tokens.css`. Self-hosted Atkinson Hyperlegible (`ui/vendor/atkinson-hyperlegible/`) keeps the dashboard 100% offline.

## Surfaces & Layout
- Single-column calm priority flow (`max-width: 1280px`, centred): Needs you strip → Machines table with sliding status magnets (signature) → Collapsible Post bar → Tabbed Work & Activity (`Tasks` / `Proposals` / `Recent`) → Quiet Connections summary.
- Three lightness steps (`paper`, `paper-2`, `paper-3`) separated by 1px `--color-rule` hairlines. Zero drop-shadows on panels (`--shadow-card: none`).
- Semantic colour only: amber (`--color-accent`) for human action and warnings, cool blue (`--color-cool`) for machine/instrument links and IDs, green (`--color-ok`) for working/accepted, red (`--color-bad`) for needs-you/blocked.

## Controls
- Primary: `--color-accent` fill with `--color-accent-ink` text · `6px` radius · `36px` height.
- Secondary: `1px solid var(--color-rule-2)` outline on `--color-paper-2` · same radius and height.
- All interactive controls ship default, hover, instant `:focus-visible`, `:active`, and three-channel `:disabled`.

## Motion
- Character: calm; state changes only (`--dur-micro` 120ms, `--dur-short` 220ms, `--ease-out`), GSAP single-shot magnet slide on state change, zero looping animation, full `prefers-reduced-motion: reduce` fallback.

## Exports
`ui/tokens.css` and `ui/base.css` in this project.
