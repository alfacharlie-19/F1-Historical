# Pages

Global: shared top nav on every page. Points are always shown as scored in that season (no era adjustment). Team color per constructor-season comes from config; logos for recent teams only, name + color otherwise. Flags from country codes.

## Home
- **Purpose:** Welcome page and entry point
- **Shows:** Short intro, card per page with one-line description, "next race" card (current season)
- **Data:** races (next scheduled)

## Season overview
- **Purpose:** How did a season play out, for drivers and constructors?
- **Shows:**
  - Leader tiles: most wins, poles, podiums (driver + constructor)
  - Cumulative points by round, line chart, race flags on x-axis (driver/constructor toggle)
  - Championship position bump chart (driver/constructor toggle)
  - Sortable stats table: wins, poles, podiums, fastest laps, DNFs, points (driver/constructor toggle)
  - Calendar: completed races show winner + link to Race detail; upcoming show date, circuit, sprint flag
- **Filters:** Season (era narrows season list), constructor, race (standings as of that round)
- **Data:** races, race results, sprint results, qualifying, driver/constructor standings, points rules config, team colors config

## Race detail
- **Purpose:** What happened in a single race? Drill-down from Season, also in nav
- **Shows:** Circuit info, track layout (2018+ only), quali → grid → finish table with positions gained/lost and points earned, DNF list with reasons
- **Filters:** Season, race
- **Data:** races, circuits, qualifying, race results (grid, position, reasonRetired, points), FastF1 layout SVGs
- **Notes:** Layouts pre-generated from FastF1 per circuit-season, 2018+. No map before 2018.

## Driver profile
- **Purpose:** How good was this driver across their career?
- **Shows:**
  - Career stats, teams by season
  - Points per season, with % of team points
  - Cumulative points by round vs. a chosen comparison season (default: previous); badge if points system differs
  - Grid → finish Sankey (hover lists races; DNF node; season filter)
  - Teammate head-to-head, finish distribution
- **Filters:** Driver, season
- **Data:** results, qualifying, standings, teammates (derived), constructors

## Constructor profile
- **Purpose:** How did this team perform over time?
- **Shows:** Titles, wins per season, driver lineup history, stacked bar of each driver's share of team points per season, name/lineage history (e.g. Racing Point → Aston Martin)
- **Filters:** Constructor, season range
- **Data:** constructor results/standings, entrants, constructor chronology (verify in F1DB)

## Era comparison
- **Purpose:** Who dominated each era?
- **Shows:** Top drivers/teams per era by win %, podium %, pole %, titles
- **Filters:** Era
- **Data:** eras config, results, qualifying, final standings

## All-time leaderboards
- **Purpose:** Who leads in wins, poles, podiums, titles?
- **Shows:** Sortable leaderboard, raw vs. per-start toggle
- **Filters:** Stat, min starts, era, team
- **Data:** results, qualifying, standings

## Head-to-head
- **Purpose:** Compare any two drivers
- **Shows:** Side-by-side stats, shared races, career arcs
- **Filters:** Driver A, Driver B
- **Data:** results, standings, team history

## Scenario planner
- **Status:** v1 built 3 December 2026 (`#/scenarios`).
- **Purpose:** What if a driver wins, or finishes 2nd or 3rd, in the next race or two or three? Try out results for the races still to come and see how the championship could end.
- **Starting point:** After any round of any season, defaulting to the latest completed round. This matters because a planner limited to the current season has nothing to show once a title is decided (2026 was decided before Abu Dhabi: 427 vs 316 with 25 points left), and it lets people replay past title fights (e.g. 2021 before Abu Dhabi).
- **Inputs:**
  - Season and the round to start after
  - How many races ahead to plan: next 1, 2, 3 or all remaining
  - Per race, a finishing position for each chosen driver. The top 4–6 in the standings at the starting round are added by default, and others can be added. Sprint weekends get a second row for the sprint. For 2019–2024 there's a checkbox for the fastest-lap point.
  - Presets: "X wins all remaining", "X finishes P2 every time", "rival gets nothing"
  - Drivers with no position set score 0 (shows the best case for whoever is being tested)
- **Shows:**
  - Table of projected standings: points, change in position and gap to the leader
  - Cumulative points chart (same as Season), with the scenario rounds drawn as dashed lines
  - "Can Still Win?" card: the most points each driver could still score against the leader's total, and which round the title is decided at in the scenario
  - Constructors' standings worked out from the same picks (team of each driver at the starting round)
- **State:** Scenario saved in the URL hash so a link brings it back
- **Data:** season JSON (races, standings by round, results for countback), plus a new `rules` block per season: race and sprint points tables, fastest-lap rule and countback rule, exported from `season_rules.csv` and `scoring_scales.csv`
- **Build:**
  1. Pipeline: add the `rules` block to `season/<year>.json`
  2. `site/src/lib/scenario.js`: pure function, current standings + picks + rules → new standings, ties broken by countback. All in the browser, no backend.
  3. Page: picks grid, table, chart, "Can Still Win?" card
  4. Tests: start from round N of past seasons, enter the real results, and check the output matches the official final standings exactly
- **Notes:**
  - v1 leaves out seasons where only a driver's best results counted (up to 1990, `has_drops`). Show a note for them instead.
  - Later: a mode where unset drivers finish at their season average, support for best-results seasons, and clinch conditions spelled out ("X clinches if they finish ahead of Y")
