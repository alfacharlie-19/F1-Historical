---
name: F1 Historical
description: Every Formula 1 championship since 1950, scored with each season's own rules.
colors:
  paper: "#f7f7f5"
  sheet: "#ffffff"
  quiet-fill: "#f0f1ed"
  hairline: "#e3e4e0"
  control-rule: "#c8cac4"
  ink: "#16171b"
  ink-secondary: "#4b4e57"
  ink-tertiary: "#686c77"
  timing-red: "#d20a1e"
  timing-red-ink: "#ffffff"
  muted-series: "#d3d5cf"
  gain-green: "#1b7a44"
  loss-red: "#b3261e"
  pair-a: "#16171b"
  pair-b: "#2b6cb0"
typography:
  display:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "2.75rem"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.02em"
    fontVariation: "'wdth' 125"
  headline:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "1.15rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.005em"
    fontVariation: "'wdth' 112"
  title:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 600
    lineHeight: 1.1
  stat:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "1.9rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.01em"
    fontFeature: "'tnum'"
  body:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  table:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.9rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "'tnum'"
  label:
    fontFamily: "Archivo, system-ui, -apple-system, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 500
    lineHeight: 1.3
rounded:
  hairline: "2px"
  tag: "3px"
  base: "4px"
  pill: "999px"
spacing:
  xxs: "4px"
  xs: "8px"
  sm: "10px"
  md: "14px"
  lg: "16px"
  xl: "20px"
  xxl: "24px"
  section: "32px"
components:
  card:
    backgroundColor: "{colors.sheet}"
    rounded: "{rounded.base}"
    padding: "20px 22px"
  button:
    textColor: "{colors.ink}"
    padding: "0 1px"
    height: "38px"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.sheet}"
    rounded: "{rounded.hairline}"
    padding: "0 16px"
    height: "38px"
  select:
    textColor: "{colors.ink}"
    padding: "0 24px 0 1px"
    height: "38px"
  segmented-option:
    textColor: "{colors.ink-tertiary}"
    padding: "0 1px"
    height: "38px"
  segmented-option-selected:
    textColor: "{colors.ink}"
  chip:
    textColor: "{colors.ink}"
    padding: "4px 0"
  chip-selected:
    textColor: "{colors.ink}"
  tag:
    textColor: "{colors.ink-secondary}"
    rounded: "{rounded.tag}"
    padding: "0 6px"
  tag-current:
    backgroundColor: "{colors.timing-red}"
    textColor: "{colors.timing-red-ink}"
    rounded: "{rounded.tag}"
    padding: "0 6px"
  nav-link:
    textColor: "{colors.ink-secondary}"
    rounded: "{rounded.base}"
    padding: "6px 10px"
  nav-link-current:
    textColor: "{colors.ink}"
  table-header:
    textColor: "{colors.ink-tertiary}"
    typography: "{typography.label}"
    padding: "8px 10px"
  table-cell:
    textColor: "{colors.ink}"
    typography: "{typography.table}"
    padding: "7px 10px"
---

# Design System: F1 Historical

## Overview

**Creative North Star: "The Timing Screen, on Paper"**

F1 Historical has race control's precision without the dark screen. Every page reads like a timing sheet printed on paper: black ink, ruled lines, columns of tabular figures, and one red that means "this is the one that matters right now". The data sets the pace. Team colours carry identity, and the interface stays black, white and grey so those colours can do their job in charts.

Density is high but orderly. Pages are stacks of flat white cards on a warm off-white page, each holding a table, a chart, or a row of stat tiles split by hairlines. Display type is Archivo stretched wide and set heavy, like a car number. Everything else is plain Archivo at normal width. Light only: there is no dark mode, by decision.

**Key Characteristics:**
- Light only: paper page, white cards, near-black ink.
- One red, reserved for current or selected.
- Archivo throughout; width and weight do the hierarchy work, not extra fonts.
- Tabular figures wherever numbers line up.
- Flat cards with hairline borders; no decorative shadows.
- Team colour shows up as a thin bar or a chart line, never as a fill behind text.

## Colors

A neutral paper-and-ink palette with a single signal red, so that team colours are the only other hues on screen.

### Primary
- **Timing Red** (`timing-red`): the current or selected thing, and nothing else. The active nav tab underline, focus rings, the selected row's left edge and tint, the selected race column in the results grid, the "In 3 days" countdown tag. Text on it is **Timing Red Ink** (`timing-red-ink`).

### Neutral
- **Paper** (`paper`): the page background behind cards.
- **Sheet** (`sheet`): cards, the sticky header, controls, pop-overs.
- **Quiet Fill** (`quiet-fill`): row hover, the current row in a reference table, nested race rows.
- **Hairline** (`hairline`): card borders, row rules, gridlines, dividers between tiles.
- **Control Rule** (`control-rule`): borders on selects, buttons, segmented controls, chips and tags.
- **Ink** (`ink`): body text, headings, the primary button and selected segment fills, the heavy rule under table headers, the darkest results-grid cell (a win).
- **Ink Secondary** (`ink-secondary`): supporting text, lede copy, unselected segments, nav links.
- **Ink Tertiary** (`ink-tertiary`): labels, notes, table headers, axis-like metadata. It holds 4.9:1 on Paper.
- **Muted Series** (`muted-series`): every chart line or bar that isn't highlighted, and the "other" key in legends.

### Semantic
- **Gain Green** (`gain-green`) and **Loss Red** (`loss-red`): places gained or lost and position changes, text only. Loss Red is deliberately darker and duller than Timing Red so the two never get confused.
- **Pair A** (`pair-a`, solid) and **Pair B** (`pair-b`, dashed): driver A and driver B on Head-to-head.

### Team colours
Team colours come from `config/team_colors.csv` per constructor and season range, with a stable fallback for teams without a row. `readable()` in `site/src/lib/color.js` keeps each colour's hue and chroma but clamps its OKLab lightness to 0.43–0.78 and darkens it until it reaches 3:1 against Sheet. Always pass team colours through it; never use a raw livery hex.

### Named Rules
**The One Red Rule.** Timing Red marks what is current or selected and nothing else. It never decorates, never fills a chart series, and never means "bad". Losses use Loss Red. The podium mark in the header (and the favicon) is the one place it appears as decoration; treat that as the existing exception, not a precedent.

**The Livery Rule.** Team colour lives in a 4px bar beside a name, a chart line, or a legend key. Never put text on a team-colour fill.

**The One-Hue Grid Rule.** The results matrix is ordinal in Ink only: win darkest (Ink), podium 62% Ink, points 28%, finished 9%. Retirements are text only. Don't add colours to it.

## Typography

**Display Font:** Archivo (variable, width 62–125, weight 400–800; system-ui fallback)
**Body Font:** Archivo
**Label/Mono Font:** none; tabular figures (`font-variant-numeric: tabular-nums`) stand in for a mono.

**Character:** one family doing two jobs. Stretched to 112–125% and set at 700–800 it reads like a car number or a timing board header. At normal width it's an even, slightly technical sans for tables and prose.

### Hierarchy
- **Hero** (800, `clamp(2.3rem, 6.4cqi, 5rem)`, line-height 1.02, width 125%): the Home page headline only. Sized to the hero's own width (a container query), so "Every Formula 1 Season" stays on one line from tablet width up; on phones it breaks as Every / Formula 1 / Season, with a no-break space keeping "Formula 1" together.
- **Display** (800, 2.75rem, 1.1, width 125%, -0.02em): page titles ("2021 season", "Scenario planner"). Drops to 2rem under 640px.
- **Headline** (700, 1.15rem, 1.1, width 112%): card, chart and table titles.
- **Title** (600, 0.95rem, Ink Secondary): card kicker titles ("Next Race", "Most Wins") and sidebar section titles.
- **Stat** (700, 1.9–2rem, 1.1, tabular): the big numbers in stat tiles.
- **Body** (400, 15px, 1.5): prose; lede copy runs to 62–70ch.
- **Table** (400, 0.9rem, tabular for numbers): table cells. The results matrix drops to 0.78rem.
- **Label** (500, 0.8rem, Ink Tertiary): field labels, table headers, tile sublabels. Notes are 0.85rem in Ink Tertiary.

### Case
Chart, table and card titles use Title Case ("Points by Round", "Most Wins", "Results to Try"); short words stay lowercase unless first. Page titles, labels, notes, tooltips and button text use sentence case. This follows `CLAUDE.md`; the older "sentence case throughout" comment in `app.css` predates it.

### Named Rules
**The Car Number Rule.** Only page titles, the brand, card headline names and stat-like display text get the wide stretch. Body, labels and tables stay at normal width.

**The Tabular Rule.** Any number that sits in a column or a tile uses tabular figures, and number columns are right-aligned.

## Layout

A single centred column, 1240px max, with 24px side padding (16px under 640px). Pages open with a header block (title plus a sub-line), then a filter bar card, then a vertical stack of cards 20px apart. Inside, two-column splits (3fr/2fr or 2fr/1fr) collapse to one column at 900–980px.

Stat tiles sit in one card divided by hairlines: six across, three under 900px, two under 480px. Season's three leader tiles stack under 760px.

Spacing steps observed: 4, 8, 10, 14, 16, 20, 24, 32px. Controls wrap with a 12px × 26px gap, toggle groups sitting side by side are 32px apart, and section heads sit 14px above their content.

Home is the exception to the stack: a board and rail under the hero. The board (1.7fr) holds the Last Race and Next Race cards side by side; the rail (1fr) holds ruled sections for the current season's leaders and last year's champions. Board and rail share one height: the race cards stretch to the rail, and the rail closes on a Hairline level with the cards' bottom edge, so both columns start and end on the same lines. Under 900px the rail drops below the board with its two sections side by side; under 640px everything stacks. Options that were compared are in `design-explorations/home-opener.html` and `home-layout.html`.

Desktop comes first. On phones, the nav collapses into a "Menu" button below 820px, wide tables and the results matrix scroll sideways inside `.table-wrap`, and the results matrix keeps the driver column sticky.

## Elevation & Depth

Flat. Depth comes from tone (Paper behind Sheet) and hairline borders, not shadows. The sticky header is a white bar with a bottom hairline. The one shadow is on floating pop-overs (the driver picker list), which need to sit above the content.

### Shadow Vocabulary
- **Pop-over** (`box-shadow: 0 8px 24px rgb(0 0 0 / 0.12)`): dropdown lists that float over content. Nothing else.

### Named Rules
**The Flat Sheet Rule.** Cards never get a shadow. Hover on a clickable card darkens its border to Control Rule; it doesn't lift.

## Shapes

Barely rounded. Cards and pop-overs use a 4px radius; tags 3px; colour bars, swatches, chart keys and the solid primary button 2px. Controls have no box at all (see Ruled Line below), so no pills remain in the system.

Rules do structural work. A 1.5px Ink rule sits under table headers and under the Home "Pages" heading; 1px Hairlines separate rows and tiles. Selection is drawn with inset edges rather than fills: a 2px Timing Red underline on the current nav tab, selected grid column and pressed quick pick, a 3px one under the pressed toggle option, a 3px left edge on the selected row, a 3px bottom edge on a pressed tile.

The brand mark is the podium mark: three red bars slanted -20° at podium heights (2nd, 1st, 3rd, from left), the tallest matching the wordmark's cap height and sitting on its baseline. It is the only slanted shape in the system, and the same paths serve as the favicon (`site/public/favicon.svg`). The wordmark beside it is live text, "F1 Historical" in 800 Archivo at 125% width, in Ink. "F1" never gets its own colour or lettering, which keeps the brand clear of official F1 marks.

## Components

### Ruled Line
Controls are drawn as values sitting on rules, the same rule that sits under table headers, rather than as boxes. No control has a border, fill or radius.

### Buttons
- **Default:** underlined text. Ink, 650 weight, 0.92rem, a 1.5px underline 5px below the text, 38px tall so it lines up with selects. Hover pushes the underline to 7px.
- **Primary (`.btn.primary`):** Ink fill, Sheet text, 2px radius, the one main action in a group. Used for the main call to action on Home.
- **Focus:** 2px Timing Red outline, offset 2px.
- **Disabled:** 45% opacity, not-allowed cursor.
- **Link buttons:** in-text actions are unstyled buttons with an underline, matching links.
- **Exception:** the phone header's "Menu" button keeps a 1px Control Rule box.

### Segmented controls
The main toggle (Drivers / Constructors, plan-ahead length, rest-of-field behaviour) is a row of text tabs, 18px apart, on a 1px Control Rule baseline. Unpressed options are Ink Tertiary 600; the pressed one is Ink 700 with a 3px Timing Red bar under it. Under 640px, long segmented controls swap to a select.

### Chips
- **Highlight chips** ("In the charts") have no outline: the short chart-style line, the name in 600 weight, and a grey × that turns Timing Red on hover.
- **Quick picks** (Head-to-head teammates) are text options; the pressed one is Ink 700 with a 2px Timing Red underline.

### Cards
- **Corner Style:** 4px.
- **Background:** Sheet on Paper.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Border:** 1px Hairline.
- **Internal Padding:** 20px × 22px; filter bars use 14px × 16px; tile cards have no padding and let each tile pad itself (14–16px × 18–22px).

### Inputs / Fields
- **Style:** labelled fields stack a 0.8rem Ink Tertiary label 2px above the control. Selects are 38px: the value in Archivo 700 at 112% width, on a 1.5px Ink rule, with a small grey chevron at the right. Hover thickens the rule to 3px and darkens the chevron to Ink.
- **Scenario grid:** 32px selects in 500 weight Ink Tertiary on a Control Rule line; a cell holding a picked result gets Ink text, 700 weight and the Ink rule.
- **Add selects** ("+ Add driver") size to their label and read as text actions.
- **Focus:** 2px Timing Red outline, offset 2px.
- **Picker:** the searchable driver and team picker uses the same ruled field; clicking it turns the line into the search input. Its pop-over has A–Z, Recent and Most titles tabs (Timing Red bar under the active one), a jump rail down the left, and the list grouped to match the sort: surname letter, decade last raced, or title count. Group headings are wide 800 Archivo over an Ink rule.

### Navigation
Sticky white header, 56px tall, with the brand (wide 800 Archivo plus the red mark) and a row of text links in 500 weight Ink Secondary. Hover gives a Quiet Fill background. The current page is Ink, 600 weight, with a 2px Timing Red underline and square corners. Below 820px the links fold into a "Menu" button that drops a full-width list.

### Tables
The core of the site. Header cells are 0.8rem 600 Ink Tertiary over a 1.5px Ink rule; body rows have 1px Hairline rules and a Quiet Fill hover. Numbers are tabular and right-aligned. Names carry a 4px team-colour bar and, where relevant, a flag. Clickable rows get a pointer; the selected row gets a 3px Timing Red left edge and a 4% red tint.

### Stat tiles
A row of figures in one card, divided by hairlines: a Title kicker, a Stat number, and a 0.8rem Ink Tertiary sub-line. Tiles that switch the view below are buttons; the pressed one gets a 3px Timing Red bottom edge.

### Charts
Observable Plot, styled to match: 12px Archivo with tabular figures in Ink Secondary, Hairline gridlines, an Ink Tertiary zero rule. Highlighted series are 2px lines in their (readable) team colour, with the second driver of a team dashed; every other series is a 1px Muted Series line. Lines end in a 4px dot with a Sheet ring and a bold "VER 395.5" label. On hover, other series fade to 15% opacity. In Scenarios, real results are solid and planned results dashed, split by a dotted rule. Race flags sit along the x-axis.

On the Drivers page, Start to Finish (a flow from grid band to result band) and Finishing Positions (bars) share one card. Both draw at the same height and share one race list underneath. A "Colour by" segmented control colours both the same way, through `makeSplit()` in `site/src/lib/driver.js`, so a colour means the same thing in each chart:
- **Result** (default): one (readable) team colour, from the selected season's team or else the team driven for most, run as an ordinal ramp. A win is the darkest (38% Ink mixed in), a podium is the team colour, P4–P10 is 55% and P11 or lower is 26% on Sheet, and didn't finish is Muted Series. No key; the band labels name it.
- **Team:** each race in the colour of the team driven for, with a key.
- **Places gained:** Gain Green for gained, Ink Tertiary for held, Loss Red for lost, Muted Series for didn't finish, with a key.
Flow bands are 62% opaque, rising to 95% on hover while the rest drop to 14%. Node bars stay Ink.

### Track maps

Race pages show the outline of the layout raced that year in a fixed 260×156 slot to the right of the title, drawn straight on Paper with no card, border or caption. The header is a two-column grid, so a long race name wraps inside the title column and the map sits in the same place on every race; the header is never shorter than the map slot, so the results start at the same height with or without a map. Each outline is scaled to cover about the same area (24,000 px², capped by the slot) and sits against the slot's right edge. The line is 3px Ink with round joins, with a short 2.5px Ink tick across the track at the start/finish line where the source gives one. Timing Red stays for selection, so the tick is Ink. Sources are credited in the site footer. A layout with no outline shows nothing in the slot. On phones the map stacks under the title.

### Tags
Small inline labels (0.75rem, 500 weight, 3px radius, Control Rule border, Ink Secondary). The current variant fills with Timing Red.

## Do's and Don'ts

### Do:
- **Do** keep every page light: Paper behind, Sheet cards, Ink text.
- **Do** reserve Timing Red for current or selected state, focus rings included.
- **Do** run every team colour through `readable()` before drawing it.
- **Do** set every number column in tabular figures, right-aligned.
- **Do** draw selection with inset edges (2–3px Timing Red) instead of new fills.
- **Do** keep un-highlighted chart series in Muted Series so the chosen few stand out.
- **Do** use Title Case for chart, table and card titles and sentence case for everything else.
- **Do** let wide tables scroll sideways on phones rather than squeezing columns.

### Don't:
- **Don't** add a dark mode or dark-themed sections. The site is light only.
- **Don't** use Timing Red to decorate, to fill a chart series, or to mean "bad"; that's Loss Red.
- **Don't** put text on a team-colour fill or use raw livery hex values.
- **Don't** give cards a drop shadow; only floating pop-overs get one.
- **Don't** add a second typeface; vary Archivo's width and weight instead.
- **Don't** colour the results matrix beyond its Ink ramp.
