# Pages

Global: shared top nav on every page. Points are always shown as scored in that season (no era adjustment). Team color per constructor-season comes from config; logos for recent teams only, name + color otherwise. Flags from country codes.

## Home
- **Purpose:** Welcome page and entry point
- **Shows:** The heading "Every Formula 1 Season" (no intro paragraph) with "Open the {year} season" and "Latest race". Under it, board and rail: on the left, a Last Race card with the podium (winner's race time, gaps for 2nd and 3rd) beside the Next Race card; on the right, "{year} Leaders" (drivers' and constructors' leaders with points and wins), then "{last year} Champions". Then a list of every page with a one-line description.
- **Rolls over by itself:** the years come from the data, so the labels move on each season. Leaders stay hidden until a round of the new season has run. The label is "Leaders", not "Champions", even once a title is decided.
- **Data:** `index.json` (next race, last race, last year's champions), the current season file (leaders), the last race file (podium)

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
- **Shows:** Circuit info, track map of the layout raced that year, quali → grid → finish table with positions gained/lost and points earned, DNF list with reasons
- **Filters:** Season, race
- **Data:** races, circuits, qualifying, race results (grid, position, reasonRetired, points), FastF1 layout SVGs
- **Notes:** One outline per F1DB circuit layout, in `config/track_maps.json`, written by `pipeline/track_maps.py`. Layouts raced since 2018 are traced from FastF1 position data, which also covers older races on the same layout; layouts not raced since 2018 use the open f1-circuits outline when its length matches. Other older layouts show no map. Lap length and turns are the layout's, not the circuit's current ones.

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
- **Status:** v1 built 3 December 2026 at `#/scenarios`, on branch `scenario-planner` in PR #5. PR #5 is stacked on PR #4 (`light-redesign`), so merge #4 first.
- **Purpose:** What if a driver wins, or finishes 2nd or 3rd, in the next race or two or three? Pick results for the races still to come and see how the championship could end.
- **Why any season:** A planner limited to the current season has nothing to show once the title is decided. 2026 was decided before Abu Dhabi (427 vs 316 with 25 points left). Past title fights (e.g. 2021 before Abu Dhabi) are the interesting use most of the year.

### How v1 behaves
- **Seasons:** 1991 onward (36 seasons). Earlier seasons counted only each driver's best results, so they're left out. `index.json` flags supported seasons with `scenario`, and a pre-1991 URL shows a note.
- **Start after:** "Start of season" or any completed round. Defaults to the latest completed round. For a finished season it defaults to three rounds from the end.
- **Plan ahead:** next 1, 2 or 3 races, or all (when more than 3 remain). Standings run to the end of the plan. Planned races with no picks still count as run.
- **Picks grid:** one row per driver, up to 8.
  - The top 6 at the starting round are added by default. At the start of a season everyone is on 0, so it uses last season's final order instead.
  - Sprint weekends add a sprint dropdown. 2019–2024 add a fastest-lap checkbox, which scores only with a top-ten finish.
  - Dropdowns show who already holds a position ("P1 · NOR"). Choosing it moves it to the new driver.
  - Each dropdown also offers "No points", which pins a driver to zero for that race or sprint.
- **Drivers you don't set** (decided 3 December 2026): by default they score their season average, for every driver, whether or not they're in the grid.
  - The race average is Grand Prix points (fastest lap included) per Grand Prix entered up to the starting round. The sprint average is sprint points per sprint entered, and applies only on sprint weekends. Both are rounded to 0.1, and double points apply to the race average.
  - Only drivers entered at the starting round get an average. At the start of a season nobody has one, so everyone scores nothing.
  - Empty dropdowns show the average ("Avg 17.2 pts").
  - A "Drivers you don't set" toggle switches to "Score nothing", which was v1's behaviour.
- **Quick fill:** "Wins every race", "P2 every race", "P3 every race", "Scores nothing" (sets "No points"), "Clear all", and "Fill with what happened" when every planned race has been run. "Fill with what happened" also sets "No points" for anyone who didn't score, so no averages fill in and the result matches the real standings.
- **Shows:**
  - "{Drivers|Constructors} After Round N": position change, start points, points added, total, gap, can still win
  - "Can Still Win?": who's still in it and their maximum possible points, plus when the title is (or was already) decided
  - "Points by Round": real results solid, scenario dashed. It draws the grid drivers plus the projected top four scorers.
- **Constructors:** scored from the same driver picks, using each driver's team at the starting round.
- **Points rules:**
  - Scheduled changes apply (2014 Abu Dhabi double points).
  - Half points for stopped races don't apply, because they're an outcome, not a rule (confirmed 3 December 2026).
  - Ties are broken by countback, using that season's rule.
- **URL state:** `#/scenarios/<year>?c=constructor&from=<round>&n=<1|2|3|all>&d=<driver ids>&p=<picks>&rest=zero`. Picks look like `20r:lewis-hamilton:1,20s:max-verstappen:2,20f:lewis-hamilton` (r race, s sprint, f fastest lap). Position `0` means "No points". Leaving out `rest` means season averages.

### Where the code is
- `pipeline/export.py`:
  - `scoring_rules()` writes a `rules` block into each `season/<year>.json` (race and sprint points tables, fastest-lap points and rule, countback rule, `supported`)
  - `race_adjustment()` adds `adjust` to races with a config points change
  - the `scenario` flag in `index.json`
- `site/src/lib/scenario.js`: pure engine with no Svelte or DOM.
  - `runScenario(season, champ, fromRound, picks, { through, adjustments, rest })` returns the projected rows, the rounds, `maxLeft` and `decided`. `rest: "average"` gives drivers without a pick their season average.
  - `seasonAverages()` works out each driver's race and sprint averages
  - `actualPicks()` turns real results into picks, with 0 for every driver who didn't score
  - `encodePicks()` / `decodePicks()` / `setPick()` / `takenBy()` handle the URL and the grid
- `site/src/pages/Scenarios.svelte` is the page. `scenarioChart()` in `site/src/lib/charts.js` draws the chart.
- Tests:
  - `site/tests/scenario.test.js` (run with `npm test` in `site/`). The replay test starts from several rounds of every supported season, enters the real results, and must reproduce the official final standings for every driver and team. It runs once with averages on and once with them off. Constructors' seasons with a points penalty (1995, 2000, 2018, 2020) skip starts from before the penalty.
  - `tests/test_site_data.py::test_scoring_rules_for_the_scenario_planner`

### Open decisions
- The nav label and position: "Scenarios" is last in the nav for now. Decide after trying the page.

### Next steps
- Merge PR #4, then PR #5.
- Rebuild the data after Abu Dhabi (6 December 2026) from the next F1DB release.
- Later ideas:
  - seasons where only the best results counted (before 1991)
  - clinch conditions spelled out ("X clinches if they finish ahead of Y")
  - a "Try a scenario" link from the Season page
