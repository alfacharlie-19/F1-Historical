# F1 historical dashboard: plan

Written 1 December 2026, revised 3 December 2026. **Status: source, stack, Indy 500 handling and the page list approved; era boundaries still open. The page list lives in [PAGES.md](PAGES.md). The build happens separately in Claude Code.** The working copy of this plan is a Claude Doc; this file is a snapshot of it.

Use F1DB as the single source of record, build everything in a small Python + DuckDB pipeline, and publish precomputed JSON to a static site on GitHub Pages. Total cost is $0 a month. The whole dataset is a few megabytes, so BigQuery, DuckDB-WASM and any server are more machinery than this needs.

- **Data:** [F1DB](https://github.com/f1db/f1db) for the 1950 backfill and for updates (it publishes a new release after every race, CC BY 4.0). Jolpica is the cross-check and the fallback when F1DB is slow. FastF1 is used only to pre-generate track layout SVGs (2018 on). OpenF1 or Jolpica is the fallback for the upcoming calendar if F1DB doesn't carry it.
- **Points:** recompute every season from a points-rules config, then diff against the official standings stored in F1DB. Any mismatch fails the build.
- **Updates:** a scheduled GitHub Action checks for a new F1DB release, rebuilds the whole dataset (it takes seconds), validates, and redeploys. Late penalties are handled for free because nothing is incremental.
- **Front end:** Vite + Svelte + Observable Plot reading static JSON. It can be swapped later without touching the pipeline.

The all-time era filter doesn't need in-browser SQL. A per-driver, per-season stats table is about 3,500 rows, and plain JavaScript can sum any year range instantly.

## 1. Data sources

F1DB is the best fit for both jobs: it covers 1950 to now in one downloadable SQLite file and already separates qualifying from starting grid.

| Source | Status (checked 1 Dec 2026) | Coverage | Limits | Licence | Role here |
| --- | --- | --- | --- | --- | --- |
| [F1DB](https://github.com/f1db/f1db) | Active. Releases are versioned by round (e.g. v2026.8.2) and published "as soon as possible after every race" | All championship seasons 1950 to present: qualifying, pre-qualifying, starting grid, race, sprint, sprint grid, fastest laps, pit stops, driver and constructor standings, `sharedCar` flag, entrants/chassis/engines | None. It's a file download (SQLite, CSV, JSON, SQL dumps) | CC BY 4.0, commercial use allowed with attribution | **Backfill and ongoing updates** |
| [Jolpica](https://github.com/jolpica/jolpica-f1) | Active, volunteer-run, Ergast-compatible routes at `api.jolpi.ca/ergast/f1/`. Hosting costs about $45/month on donations | Ergast's historical range (docs don't state a start year). Results, qualifying, sprint, laps, pit stops, standings | 4 req/s burst, 500 req/hour, and the docs say limits "will decrease". Custom User-Agent required. CSV dumps free 14 days after upload | CC BY-NC-SA 4.0, non-commercial only. No uptime guarantee | **Cross-check and fallback** for the latest round |
| [OpenF1](https://openf1.org) | Active. Free historical tier needs no key; live data is €9.90/month | 2023 onward only. Has session results and starting grid; championship endpoints are labelled beta | 3 req/s, 30 req/min free | CC BY-NC-SA 4.0, unofficial | Fallback for the upcoming calendar only, if F1DB lacks it |
| [FastF1](https://github.com/theOehrly/Fast-F1) | Active Python library (v3.10.0 latest). Not a data source itself | Results come from Jolpica; timing and telemetry from F1 live timing, roughly 2018 onward | F1 started requiring authentication on its data APIs in Oct 2026, so FastF1 now needs an F1TV Access login for timing data | MIT library; data terms are the upstream ones | **Track layout SVGs, 2018 on**, generated once per circuit-season and committed |

Data caveats handled in the pipeline:

- **Non-championship races** aren't in F1DB or Jolpica, so they can't be counted by accident. The README will say so.
- **The Indianapolis 500** (1950-1960) is in both, because it was a World Championship round for drivers. It will be tagged `is_indy500` and counted by default, with a site-wide toggle to exclude it. It never counted for constructors (1958-1960).

The APIs couldn't be called directly from the planning environment (its network proxy blocks those hosts), so the status column comes from each project's own docs and release pages. Phase 1 starts by downloading F1DB and confirming row counts.

## 2. Data volume

About 190,000 rows across the tables we need, and 3-5 MB once trimmed to what the site publishes. These are real counts from the F1DB release downloaded on 2 December 2026, which already includes the Qatar GP (round 22, 29 November). The full F1DB file is 74 MB uncompressed (16 MB zipped) because it carries practice, warm-up and other data we won't publish.

| F1DB table | Rows, 1950-2026 R22 |
| --- | --- |
| Races | 1,172 |
| Race results | 27,775 |
| Qualifying (final classification) | 27,192 |
| Starting grid | 26,012 |
| Fastest laps (every driver's best lap) | 17,322 |
| Driver standings per round | 21,710 |
| Constructor standings per round | 10,731 |
| Sprint results / sprint grid / sprint qualifying | 612 / 611 / 488 |
| Pre-qualifying | 647 |
| Season entrant-driver links | 3,886 |
| Drivers / constructors / circuits | 921 / 187 / 78 |

Lap-level data and pit stops (22,831 rows) are left out; none of the views need them. F1DB's per-round driver standings appear to list only drivers with points, which is fine for validation; the site's own standings will include everyone.

## 3. Storage and hosting

Recommendation: a plain static site on GitHub Pages, fed by JSON files that the pipeline precomputes.

| Setup | Cost | Maintenance | How updates work | Performance at this size |
| --- | --- | --- | --- | --- |
| **Static site (Vite + Svelte + Observable Plot) on GitHub Pages, precomputed JSON** (recommended) | $0 | Lowest. Dependabot bumps; no runtime | Action rebuilds data, commits JSON, Pages redeploys | Season page loads ~100-300 KB. Instant |
| Same, but Parquet + DuckDB-WASM in the browser | $0 | Low | Same | ~4-7 MB first load, 1-2 s startup. Only worth it for ad-hoc SQL |
| [Observable Framework](https://github.com/observablehq/framework) on Pages | $0 | Low-medium. Still maintained (v1.13.x), hosted deploy deprecated, slow pace | Data loaders at build time | Fast; less control over custom interactivity |
| [Evidence](https://evidence.dev/blog/evidence-core) on Pages | $0 | Medium. Rebuilt as "Evidence Core" in Aug 2026, in flux | SQL files + build | Built for SQL-and-table reports |
| Streamlit Community Cloud | $0 | Medium. Apps sleep when idle, 10-30 s wake | Push to repo | Cold starts hurt a low-traffic site |
| BigQuery + Looker Studio | Pennies | Low infra, but per-round elimination logic is awkward | Load job after each race | Overkill for 150k rows |

The data layer stays independent: the pipeline writes versioned JSON plus a Parquet copy of every table to `data/`, which any front end can read.

### Public repo and search visibility (decided 2 December 2026)

The repo is public, which keeps GitHub Pages and Actions free on a personal account.

- **The site stays out of search results** via `<meta name="robots" content="noindex">` on every page. Anyone with the link can use it. Don't also disallow crawlers in `robots.txt`: a blocked crawler never sees the noindex tag, and the bare URL can still be listed if someone links to it.
- **The repo itself is searchable** on GitHub and can appear in Google. Keep keys and personal notes out of commits.
- **Attribution:** README and site footer credit F1DB (CC BY 4.0) and say the project is unofficial.
- **Scheduled Actions pause after 60 days without repo activity.** The off-season (early December to early March) is about 90 days with no race data, so the update job refreshes a last-checked date in `data/manifest.json` once a month to keep a commit landing. If it pauses anyway, re-enable it in the Actions tab.

## 4. Update pipeline

One GitHub Action rebuilds the entire dataset from the newest F1DB release whenever a new release appears. Late changes need no special handling: a penalty applied on Wednesday is in the next release, and every derived number recomputes from it.

1. **Trigger.** Cron every 6 hours from Sunday evening to Thursday, plus a manual run button. Exits early if the latest F1DB release tag matches `data/manifest.json`.
2. **Fetch.** Download the F1DB SQLite release asset; record version and checksum.
3. **Transform.** Python + DuckDB build the model below and recompute all points from config.
4. **Validate.** The build fails, and nothing deploys, if:
    - recomputed standings differ from F1DB's official standings for any season, except seasons listed in `known_discrepancies.yaml` with a written reason
    - schema checks fail: null keys, more than one winner, duplicate grid or qualifying positions, sprints where the calendar has none
    - (warning only) the latest round's top 10 and points differ from Jolpica
5. **Diff.** Compare with the last published data and write a changelog line per change, used as the commit message.
6. **Publish.** Commit `data/`; GitHub Pages redeploys. On failure the Action opens a GitHub issue.

**As built** (`.github/workflows/update.yml`, `pipeline/update.py`): runs at 18:00 UTC on Sunday and every 6 hours Monday to Thursday, plus "Run workflow" in the Actions tab, which can also force a rebuild, pick a tag or do a dry run (build and report, commit nothing). `pipeline.update` builds into a work folder and replaces `data/` only when validation passes; the workflow then runs `pytest` and the site's tests and build, commits `data/` with the changelog as the message (new results, champions or leader changes, corrected races, other changed pages, validation result) and starts `pages.yml` itself, because pushes made with the workflow's own token don't trigger other workflows. Any failure commits nothing and opens an issue, or comments on the open one. The Jolpica cross-check (step 4, warning only) is `pipeline/jolpica.py`: it compares the latest round's race and sprint top 10 and every points finish with the Jolpica API, matching drivers by car number. A difference, or Jolpica having no results yet, adds a warning line to the changelog and a warning in the run; it never stops the update. It runs only in the update, not in `pipeline.build`, so CI never depends on Jolpica.

**Keepalive:** GitHub pauses scheduled workflows after 60 days with no repository activity. When no new release has appeared for 28 days, the job writes `last_checked` in `data/manifest.json` and commits it. If the schedule does get paused, re-enable it from the Actions tab ("Update data", then "Enable workflow") or with `gh workflow enable update.yml`.

**Track layouts (separate, occasional step):** `pipeline/track_maps.py` draws one outline per F1DB circuit layout into `config/track_maps.json`, which is committed and read by the normal build. Layouts raced since 2018 are traced from FastF1 position data (the fastest qualifying lap at the latest race on that layout); layouts not raced since 2018 fall back to the MIT-licensed [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) outlines when the length matches F1DB's. It runs when a new circuit or layout appears, not on every update, so the F1TV login FastF1 now needs never goes into the scheduled Action.

**Current-season calendar:** the same post-race rebuild writes the full current-season schedule (completed and upcoming rounds, circuit, date, sprint flag). It feeds the Season page calendar and the "next race" card on Home, with no separate maintenance.

**When F1DB is slow or wrong:** `overrides.yaml` holds hand-entered corrections (race, driver, field, value, source link), applied on top of F1DB, with a warning once F1DB agrees so stale overrides get removed.

## 5. Points rules, eras and data model

### Points rules config

| Config table | Key | What it holds |
| --- | --- | --- |
| `scoring_scales` | scale_id, position | Points per position, e.g. `s1950` = 8-6-4-3-2, `s2010` = 25-18-15-12-10-8-6-4-2-1, `sprint2022` = 8 down to 1 |
| `season_rules` | season, championship, round_from | Race scale, sprint scale, fastest-lap points and eligibility, shared-drive rule, constructor rule (best car / all cars), Indy counted or not |
| `drop_rules` | season, championship, block | Best N results counted per block of rounds (handles split seasons) |
| `race_adjustments` | race_id, session | Multiplier and reason: half points, 2014 double points, shortened-race scales from 2022 |
| `result_rulings` | race, session, driver | Results that score nothing (F2 entries, push starts, unregistered cars) or a fixed amount. Added in Phase 1 |
| `points_penalties` | race, championship, competitor | Points deductions, e.g. constructors' penalties. Added in Phase 1 |
| `exclusions` | season, championship, competitor | Excluded from a championship. Added in Phase 1 |

Rules to cover:

- **Scale changes:** 1950, 1960, 1961, 1991, 2003, 2010. Constructor scales occasionally differed from drivers' in early years.
- **Fastest lap:** 1 point 1950-1959, ties split (seven drivers shared it at the 1954 British GP). 1 point again 2019-2024 for a top-10 finisher. Dropped from 2025.
- **Dropped scores:** 1950-1990, ending with best 11 of 16 in 1981-1990. 1988 is the classic check.
- **Shared drives:** points split equally through 1957; from 1958 shared cars scored nothing.
- **Constructors:** from 1958; only the best-placed car scored until 1978; Indy 500 never counted.
- **Half points:** 1975 Spain and Austria, 1984 Monaco, 1991 Australia, 2009 Malaysia, 2021 Belgium.
- **Double points:** 2014 Abu Dhabi only.
- **Sprints:** 3-2-1 in 2021, 8 down to 1 from 2022; format changes recorded but don't change scoring.

The config must handle all four of sprints (2021 on), the fastest-lap point (1950-1959 and 2019-2024), dropped results and shared drives; validation fails if any of them is missing for a season that needs it.

**Points are always shown as scored in that season, everywhere on the site.** Era-adjusted points are dropped entirely: no toggle, no rescoring under another system, no "% of maximum". Cross-era comparison uses rate stats instead: win %, podium %, pole % and titles.

Validation covers every season. Hand-checked first: 1950, 1954, 1958, 1964, 1976, 1988, 2009, 2014, 2019, 2021, 2026.

### Remaining-points math

Best possible counted total = best-N of (actual results so far plus a maximum score in every remaining round), including sprint, fastest lap and known multipliers. Constructors' maximum is a 1-2 finish (one car's win before 1979). Eliminated when best possible is below the leader's current counted total; clinched when nobody else can reach the leader. Exact ties go to countback and show as "alive only on countback".

### Eras (editable in `eras.csv`)

Open question: these 9 boundaries are a working draft, cut from 13. Each boundary is a change big enough to reshuffle the competitive order.

| Era | Years | Boundary reason |
| --- | --- | --- |
| Early years | 1950-1960 | Front-engined cars; 4.5 L, then 2.5 L from 1954. Rear engines take over by 1959-60 |
| 1.5-litre | 1961-1965 | 1.5 L engine formula |
| 3-litre | 1966-1976 | 3.0 L formula; wings arrive 1968 |
| Ground effect and turbo | 1977-1988 | Venturi floors, then flat floors from 1983; turbos until the 1989 ban |
| Naturally aspirated | 1989-2005 | 3.5 L, then 3.0 L V10 from 1995; active aids banned for 1994 |
| V8 | 2006-2013 | 2.4 L V8; 2009 aero reset, KERS and slicks fall inside it |
| Turbo hybrid | 2014-2021 | 1.6 L V6 hybrid power units |
| Ground effect returns | 2022-2025 | Venturi floors, 18-inch wheels |
| Active aero | 2026- | New power units, active aero, smaller cars |

### Data model

| Table | Key | Notes |
| --- | --- | --- |
| `core.race` | race_id | season, round, date, circuit_id, grand_prix_id, is_indy500, has_sprint, era_id |
| `core.driver` | driver_id | display name, short name, code, nationality |
| `core.constructor` | constructor_id | name, color |
| `core.entry` | race_id, driver_id, constructor_id | Who drove for whom at each race; mid-season changes and shared cars |
| `core.qualifying` | race_id, driver_id | Qualifying position and times only |
| `core.grid` | race_id, session, driver_id | Starting grid, separate from qualifying; pit-lane starts flagged |
| `core.result` | race_id, session, driver_id | race or sprint; position, status_class (Finished / DNF / DSQ / DNS / NC / DNQ), raw reason, laps, shared_car |
| `core.fastest_lap` | race_id, driver_id | Ties allowed |
| `core.official_standing` | race_id, championship, competitor_id | From F1DB; validation only |
| `config.*` | | Scoring, drop rules, adjustments, eras, team colours |
| `mart.points` | race_id, session, championship, competitor_id | Points scored, counted vs dropped |
| `mart.standings_by_round` | season, round, championship, competitor_id | Cumulative points, position, max available, gap, eliminated / clinched |
| `mart.season_stats` | season, driver_id or constructor_id | Starts, wins, poles, podiums, fastest laps, points, titles |

**Branding config:**

- `team_colors.csv`: one colour per constructor-season (constructor_id, season, hex). This is the main way teams are identified across the site.
- Logos only for recent and current teams, as hand-collected SVGs in the repo (`assets/logos/`). Any team without one falls back to name + colour.
- Flags come from F1DB country codes through a flag icon library; nothing hand-maintained.

Drivers who switched teams mid-season show one line with markers where the team changed.

## 6. Build order

Each phase lands as its own pull request and ends with something usable.

1. **Data and points engine.** Repo skeleton, F1DB download, core tables, scoring config, standings recomputation, validation report.
2. **Season view.** Static site with year picker, drivers/constructors toggle, race-by-race chart, per-race results.
3. **Remaining-points tracker.** Max available, gap, eliminated / clinched per round.
4. **Automated updates.** The GitHub Action above.
5. **Era and all-time views.** Editable eras, championships, all-time leaders with era and year-range filters.
6. **README and polish.**

## Decisions (2 December 2026)

- F1DB as the main source and the static-site stack: approved.
- Indy 500 (1950-1960) counts by default, matching official records. A toggle can turn it off.
- Eras: still open. The 9 in section 5 are the working draft; one option is splitting 1989-2005 at 1995 (3.5 L vs 3.0 L V10).

## Decisions (3 December 2026)

- Page list is final and lives in [PAGES.md](PAGES.md): Home, Season overview, Race detail, Driver profile, Constructor profile, Era comparison, All-time leaderboards, Head-to-head. All eight get built; no v1 split.
- No era filter on Season or Race pages (the season implies the era; era only narrows the season picker).
- Points always shown as scored; era-adjusted points dropped (see section 5).
- Track layouts pre-generated per circuit layout: FastF1 for layouts raced since 2018, open outlines for some older ones (revised 5 December 2026).
- Team colour per constructor-season in config; logos for recent teams only; flags from country codes.
- Current-season calendar on Season, "next race" card on Home, both from the normal post-race rebuild.

## Phase 1 findings (2 December 2026)

Built against F1DB v2026.22.0. Recomputed points match F1DB's official standings for all 146 season-championships (77 driver, 69 constructor), round by round as well as final. What it took beyond the rules in section 5:

- **Constructor identity is constructor + engine** (`cooper:climax`, `red-bull:honda`), because that is how the constructors' championship was scored and how F1DB stores it.
- **Tie-breaks:** F1DB orders tied competitors by countback on points-paying finishes only through 1999, and on every finishing position from 2000 (`countback` column in `season_rules.csv`). Eight ties in 1967-1999 are still ordered differently by F1DB; they are reported as warnings, not failures, because points match.
- **Result rulings** (`result_rulings.csv`): Formula 2 entries at the 1958, 1967 and 1969 German GPs, Graham Hill's 1963 French GP push start, unregistered second cars in 1984 and 1987, and three one-off 1950s shared-drive or fastest-lap credits.
- **Points penalties** (`points_penalties.csv`): constructors' deductions for 1995 Brazil, 2000 Austria, 2018 Force India and 2020 Racing Point.
- **Exclusions** (`exclusions.csv`): Schumacher 1997, McLaren 2007.
- **F1DB per-round standings use counted points** (after drops), so cumulative-points charts should draw counted totals, with gross as the faint line.
- **F1DB data quirks:** four duplicate qualifying or grid positions, listed with reasons in `known_discrepancies.yaml`.

### Check early in the build, before the pages that depend on them

- **Constructor lineage:** answered 2 December 2026: yes. `constructor_chronology` (217 rows) lists each team's line with year ranges, e.g. Minardi → Toro Rosso → AlphaTauri → RB → Racing Bulls. Loaded as `core.constructor_chronology`.
- **Upcoming calendar:** answered 2 December 2026: yes for the current season. F1DB v2026.22.0 already lists round 23 before it has run. Still to see: whether next season's calendar appears before its first race.
- **FastF1 auth:** answered 5 December 2026: yes. FastF1 3.10 signs in with an F1TV account (`python -m fastf1 auth f1tv --authenticate`, token lasts about four days) and position data loads for track outlines.

## Phase 2 notes (2 December 2026)

- Built: Home, Season overview and Race detail, plus the shared nav. The other five pages show a "coming later" placeholder.
- The results matrix from the earlier draft is on Season overview; the sprint is a tab on Race detail.
- Season leader tiles, the stats table and the matrix are computed in the browser as of the selected round, from per-round results in the season file.
- Team colours are per constructor and season range (`team_colors.csv`), not per constructor-season row, to keep the file short.
- Not yet: track maps (waiting on the FastF1 login check), the Indy 500 on/off toggle (needs points recomputed without it), and the remaining-points tracker (Phase 3).

## Home page notes (4 December 2026)

- The intro paragraph is gone; the heading is just "Every Formula 1 Season", held on one line from tablet width up.
- The "{last year} Champions" card on its own read as stale mid-season (Antonelli and Mercedes had already clinched 2026), so Home now pairs it with "{year} Leaders" in a rail beside the Last Race and Next Race cards. "Leaders" was chosen over "Champions" so the same layout works all year, every year.
- Leaders and the podium load from the season and race files in the browser; no pipeline change.

## 7. Pages and charts

**Superseded on 3 December 2026 by [PAGES.md](PAGES.md)**, which is now the page list (eight pages, including driver and constructor profiles and head-to-head). The tables below are the earlier five-page draft. Keep them as a reference for chart detail that PAGES.md doesn't spell out yet: the remaining-points title race chart, the results matrix, the sprint tab on Race, and the About the data page. Decide during the build whether each of those folds into one of the eight pages.

Original draft: five pages cover every requirement: Season, Race, Era, All-time and About the data. Every chart reads a precomputed `mart` table, so the front end only filters and draws. This adds two tables to the data model: `mart.race_results` (one row per driver per session, with qualifying, grid, finish, status and points joined) and `mart.champions` (one row per season and championship). Two optional pages (driver and constructor profiles) are listed at the end; I'd leave them out of the first build.

**Site-wide controls:** a "data as of" stamp (last race and F1DB version), an Indy 500 toggle (on by default, only visible where 1950-1960 is in range), and the same colour for each team everywhere.

### Season page (any year)

Controls: year picker, Drivers / Constructors toggle, "as of round" slider, and a highlight picker for up to 4 competitors. The constructors toggle is disabled for 1950-1957, when there was no constructors' championship, with a note saying so.

| Element | Type | Fed by | Covers |
| --- | --- | --- | --- |
| Championship position by round | Bump chart, one line per competitor, team colours; markers where a driver changed team | `mart.standings_by_round` | Position per round; drivers who changed teams |
| Cumulative points by round | Line chart. In dropped-score years, a solid line for counted points and a faint line for gross points | `mart.standings_by_round`, `mart.points` | Cumulative points per round; dropped scores |
| Title race (remaining points) | Per contender, a bar from current points to maximum possible, against the leader's current total. Eliminated contenders greyed, clinch marked, countback-only ties labelled. Follows the round slider | `mart.standings_by_round` | Max points still available, gap to leader, eliminated / clinched |
| Standings table (as of selected round) | Table: position, name, team(s), points, sprint points, counted / dropped, wins, gap to leader, max possible, status | `mart.standings_by_round`, `mart.points` | Standings; sprint points in totals |
| Results matrix | Grid: rows are competitors, columns are rounds, each cell shows finish position (or DNF / DSQ / DNS / NC), shaded by result, with a small sprint marker on sprint weekends. Click a column to open the Race page | `mart.race_results` | Race-by-race results at a glance; sprint shown separately |

### Race page (one round)

Controls: previous / next round, Race / Sprint tab on sprint weekends.

| Element | Type | Fed by | Covers |
| --- | --- | --- | --- |
| Race results | Table: finish, driver, team, qualifying position, grid position, places gained vs grid, places gained vs qualifying, status (Finished / DNF / DSQ / DNS / NC) with the reason, laps, race points, fastest-lap marker, shared-drive marker | `mart.race_results` | Finishing order, why drivers didn't finish, qualifying vs grid vs finish, points |
| Qualifying to grid to finish | Dot plot with three dots per driver joined by lines, so grid penalties and pit-lane starts stand out separately from race gains | `mart.race_results` | Positions gained or lost; grid not treated as qualifying |
| Sprint results | Same table for the sprint (sprint qualifying, sprint grid, finish, sprint points) | `mart.race_results` (session = sprint) | Sprint results and points shown separately |
| Championship impact | Small table: points and position before and after the round, and max possible after it | `mart.standings_by_round` | Links each race to the title race |

### Era page

Controls: era picker (from `eras.csv`), custom year range, Drivers / Constructors toggle.

| Element | Type | Fed by | Covers |
| --- | --- | --- | --- |
| Champions of the era | Strip of seasons, each coloured by the champion's team, labelled with the driver | `mart.champions` | Era context |
| Era leaders | Same leaderboard as All-time, pre-filtered to the era | `mart.season_stats` | Leaders by era |
| Team dominance | Stacked bars per season showing share of wins by constructor | `mart.season_stats` | Addition: shows who owned each era |

### All-time page

Controls: era filter (multi-select), year range, Drivers / Constructors toggle, Totals / Per start toggle.

| Element | Type | Fed by | Covers |
| --- | --- | --- | --- |
| Championships by driver | Horizontal bar chart, top 25, bars split by the team each title was won with | `mart.champions` | Championships by driver |
| Championships by constructor | Horizontal bar chart | `mart.champions` | Championships by constructor |
| Champions timeline | One row per season since 1950, driver and constructor champion, team colours | `mart.champions` | Context; easy reference |
| Leaderboard | Table with tabs for wins, poles, podiums, fastest laps, starts and points, top 50, filterable by era and year range | `mart.season_stats` | All-time leaders with era filter |

### About the data page

| Element | Type | Fed by | Covers |
| --- | --- | --- | --- |
| Scoring rules by season | Table generated from the config files | `config.*` | Shows the era-correct rules |
| Validation status | Table of seasons that don't match official standings, with the reason. Those seasons also get a warning badge on the Season page | validation report | Flags mismatched seasons |
| Sources and choices | F1DB attribution; Indy 500 handling; non-championship races excluded; definitions | static text | Attribution; flagged choices |

### Requirement coverage

| Your requirement | Where it lives |
| --- | --- |
| Standings race by race, cumulative points and position per round | Season: position chart, points chart, results matrix |
| Drivers / constructors toggle | Season and Era controls |
| Race results: order, DNF / DSQ / DNS / NC and why, qualifying vs finish, points | Race page: results table and dot plot |
| Sprint results and points separately and in totals | Race page sprint tab; sprint column in the Season standings; sprint marker in the matrix |
| Max points still available, gap, eliminated / clinched | Season: title race chart and standings table |
| Filter by regulation era, adjustable boundaries | Era page; `eras.csv` (boundaries still open) |
| All-time championships by driver and constructor | All-time page |
| All-time leaders in wins, poles, podiums, fastest laps, starts, points, filterable by era | All-time leaderboard |
| Era-correct points from a config table | Pipeline; shown on About the data |
| Check against official standings and flag mismatches | Validation in the pipeline; About the data page; Season badge |
| Consistent team colours; drivers who changed teams | `team_colors.csv`; markers on Season charts |
| Grid position is not qualifying position | Separate columns and dots on the Race page |
| Flag Indy 500 and non-championship choices | Indy toggle; About the data |

### Gaps and definitions to settle

- **All-time points mislead.** Settled 3 December 2026: points stay as scored, with no % of maximum or rescoring. Cross-era comparison uses win %, podium %, pole % and titles.
- **Proposed definitions to confirm before building:** a start is taking the race start (DNQ and DNS don't count); pole is first in qualifying, not first on the grid; a shared drive counts as a start for each driver; a podium in a shared car counts for each driver who shared it.
- **Shared fastest laps** in the 1950s count as a fastest lap for each driver involved.
- **Driver and constructor pages:** now in scope; see PAGES.md.
- **Mobile:** the results matrix needs horizontal scrolling on a phone. Everything else fits a single column.

## Sources

Read 1 December 2026: [F1DB](https://github.com/f1db/f1db), [Jolpica](https://github.com/jolpica/jolpica-f1), [OpenF1](https://openf1.org/docs), [FastF1](https://github.com/theOehrly/Fast-F1) and [v3.9.0 release notes](https://newreleases.io/project/github/theOehrly/Fast-F1/release/v3.9.0), [Observable Framework](https://github.com/observablehq/framework), [Evidence Core](https://evidence.dev/blog/evidence-core).
