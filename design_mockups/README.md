# Front-end redesign samples — "Aperture" direction

Two self-contained HTML pages proposing a radical rethink of the V3 front end.
No build step, no dependencies, no internet — **double-click either file** to open
it in a browser. Both work in light and dark (they follow your OS theme; the ◑
button in the top-right toggles it).

| File | What it shows |
|------|---------------|
| `01_cfo_cockpit.html` | The **CFO Cockpit** — hero liquidity figure, interactive 12-month cash-trajectory chart (hover for the monthly read-out), KPI strip with sparklines, a severity-striped "what needs attention" decision queue with jump links, and a covenant/funding position panel. |
| `02_assumptions_workspace.html` | The **Assumptions workspace** — every tunable lever in one place. **Drag any control** and the chart, funding gap, runway and closing-cash KPIs recompute live, in the same motion. This is a working demo of the "whole engine recomputes" idea, not a static picture. |

The two pages link to each other via the top nav, so you can open one and click
through as a set.

## Design direction — "Treasury instrument panel, reimagined"

A calm, premium, light-first finance UI. The character comes from **monospaced
numerics** for every figure (the financial-terminal feel) set against a humanist
sans for labels — deliberately avoiding the dark-mode + acid-green fintech cliché.
One confident money-teal accent (continuous with the existing V3 brand), status
encoded as severity-striped chips and meters, hairline rules, generous whitespace.

### Tokens (ready to port into the Streamlit theme / CSS)

**Type**
- Labels & UI: `"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif`
- Figures & data: `"Cascadia Mono",ui-monospace,Consolas,"Roboto Mono",monospace` with `tabular-nums`

**Color — light / dark**
- Page plane `#e9edeb` / `#080b0c`
- Surface (cards) `#ffffff` / `#131a1c`
- Ink primary `#0f1815` / `#eef3f1`, secondary `#566460` / `#9aaaa5`
- Accent (money teal) `#0e7c66` / `#2fbe9f`
- Status — good `#0a8f3c`, warning `#b5730a`, critical `#c1483a` (reserved; always with a label, never colour alone)

**Chart series** (colorblind-validated as a set)
- Approved budget `#2a78d6` / `#3987e5`
- Latest estimate `#0f9e73` / `#22b98c`
- Downside `#eb6834` / `#d95926`
- Policy floor — muted dashed line

## Notes

- These are **design samples / direction**, not production code. The numbers are
  illustrative (they mirror the sample dataset's shape). The assumptions page runs
  a simplified cash model in-browser purely to demonstrate the interaction.
- To adopt: either restyle the Streamlit app toward these tokens, or use these as
  the spec for a custom front end. The palette already passed the data-viz
  colorblind/contrast validation, so it's safe to lift directly.
