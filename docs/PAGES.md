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

## Ideas (not planned yet)

### Scenario planner
- **Status:** Idea only, added 2 December 2026. Scope, design and build approach still to be worked out.
- **Rough purpose:** Try out "what if" results for races still to come and see how the championship could end.
