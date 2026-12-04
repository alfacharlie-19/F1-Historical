# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The builder, an F1 fan, plus friends they share links with. Typical use: looking up how a season, race, driver or team played out, settling a debate about who was better or how a title fight could have gone, and passing a link (often with scenario state in the URL) to friends.

Not built for a general public audience. The site is public on GitHub Pages but every page is `noindex`.

## Product Purpose

F1 Historical is a historical Formula 1 dashboard covering 1950 to the present: season, race, driver, constructor, era, all-time and head-to-head views, plus a scenario planner for title fights. Its foundation is a points engine that recomputes every season under the scoring rules that applied at the time and checks the result against the official standings.

Success means the site is accurate, pleasant to dig through, and something the builder is proud to show friends.

## Positioning

A cool, personal project the builder made, not a commercial stats site. It doesn't compete with official F1 or large stats sites on reach or coverage. What it does have: points recomputed from documented rules (the build fails if they don't match the official standings) and a scenario planner that works for any past season, not just the current one.

## Operating Context

- Mostly used on a desktop for deep dives. It has to read fine on a phone; wide charts and the results matrix may scroll sideways there.
- Data refreshes after each race from a new F1DB release; a full rebuild takes about 20 seconds and redeploys the static site.
- Links are shared directly; URL state (for example scenario picks) has to survive being pasted into a chat.

## Capabilities and Constraints

- Pages: Home, Season, Race, Drivers, Constructors, Eras, All-time, Head-to-head, Scenarios. Page purposes are in `docs/PAGES.md`; the plan and decisions are in `docs/PLAN.md`.
- Static site: Vite + Svelte + Observable Plot reading precomputed JSON from `data/site/`. No server, no in-browser database, $0 a month hosting.
- Points are always shown as scored in that season. There is no era adjustment.
- The Indianapolis 500 (1950–1960) counts for the drivers' championship and never for constructors. Non-championship races aren't in the data.
- Team colours come from `config/team_colors.csv` per constructor and season range; colours are nudged on the site to reach 3:1 contrast against the background.
- Logos for recent teams only; older teams get name and colour. Track layouts exist only from 2018 on.
- Terminology: "Grand Prix", "sprint", "round", "starts", "poles", "podiums", "fastest lap", "DNF / DSQ / DNS / NC / DNQ", "Drivers' Championship", "Constructors' Championship".
- Copy: chart, table and card titles use Title Case; all other text uses sentence case (see `CLAUDE.md`).
- Open: era boundaries in `config/eras.csv` are still a draft; the Scenarios nav label and position are undecided.

## Brand Commitments

- Name: F1 Historical.
- Must state it is unofficial and not associated with Formula 1 companies, and credit F1DB under CC BY 4.0.
- Must not use official F1 marks or branding.

## Evidence on Hand

- The full championship dataset 1950 to present from F1DB (`data/site/`, `data/parquet/`).
- `data/VALIDATION.md`: the comparison of recomputed points with official standings, plus accepted discrepancies with reasons in `config/known_discrepancies.yaml`.
- No testimonials, usage numbers or press exist; don't invent any.

## Product Principles

1. Accuracy first: every number traces back to a documented rule or ruling, and exceptions are written down rather than hidden.
2. History on its own terms: show each season as it was scored then.
3. Made to be explored and shared: every view worth discussing should have a URL that reproduces it.
4. Personal, not corporate: it reads like an enthusiast's well-made project, not a product trying to sell something.
