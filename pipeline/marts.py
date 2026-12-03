"""Site-facing mart tables built on top of core.* and the recomputed points.

mart.race_results  one row per race, session and driver: qualifying, grid, finish, status
                   and the points the result scored in the drivers' championship.
mart.season_stats  one row per season, championship and competitor: starts, wins, poles,
                   podiums, fastest laps, DNFs and final standing.
"""

from __future__ import annotations

import duckdb


def build(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")

    con.execute(
        """
        CREATE OR REPLACE TABLE mart.race_results AS
        WITH drv_pts AS (
          SELECT race_id, session, driver_id, SUM(points) AS points
          FROM mart.points WHERE championship = 'driver' AND session IN ('race', 'sprint')
          GROUP BY ALL
        ),
        -- A driver can have two result rows in one race (shared drives in the 1950s);
        -- points go on their best-placed row.
        res AS (
          SELECT *, row_number() OVER (
                   PARTITION BY race_id, session, driver_id
                   ORDER BY position_display_order) AS dup
          FROM core.result
        ),
        fl AS (
          SELECT DISTINCT race_id, driver_id FROM core.fastest_lap WHERE position_number = 1
        )
        SELECT ra.season, ra.round, r.race_id, r.session, r.driver_id, r.constructor_id,
               r.engine_manufacturer_id,
               r.constructor_id || ':' || r.engine_manufacturer_id AS team_id,
               r.position_display_order AS display_order,
               r.position_number AS finish, r.position_text AS finish_text,
               r.status_class, r.reason_retired, r.laps, r.time_millis, r.gap_millis,
               r.gap_laps, r.shared_car,
               COALESCE(q.position_number, r.qualification_position_number) AS qualifying,
               COALESCE(g.position_number, r.grid_position_number) AS grid,
               COALESCE(g.position_text, r.grid_position_text) AS grid_text,
               COALESCE(g.pit_lane_start, false) AS pit_lane_start,
               r.pole_position AS pole,
               r.session = 'race' AND fl.driver_id IS NOT NULL AS fastest_lap,
               CASE WHEN r.dup = 1 THEN COALESCE(p.points, 0) ELSE 0 END AS points
        FROM res r
        JOIN core.race ra USING (race_id)
        LEFT JOIN core.qualifying q
          ON r.session = 'race' AND q.race_id = r.race_id AND q.driver_id = r.driver_id
         AND q.constructor_id = r.constructor_id
        LEFT JOIN core.grid g
          ON g.race_id = r.race_id AND g.session = r.session AND g.driver_id = r.driver_id
         AND g.constructor_id = r.constructor_id
        LEFT JOIN fl ON fl.race_id = r.race_id AND fl.driver_id = r.driver_id
        LEFT JOIN drv_pts p
          ON p.race_id = r.race_id AND p.session = r.session AND p.driver_id = r.driver_id
        ORDER BY ra.season, ra.round, r.session, r.position_display_order
        """
    )

    # Stats count Grand Prix results only (not sprints). A "start" is any classified or
    # retired race result; DNQ, DNP and DNS are entries without a start.
    con.execute(
        """
        CREATE OR REPLACE TABLE mart.season_stats AS
        WITH rr AS (
          SELECT *, status_class NOT IN ('DNQ', 'DNP', 'DNS') AS started
          FROM mart.race_results WHERE session = 'race'
        ),
        drivers AS (
          SELECT season, 'driver' AS championship, driver_id AS competitor_id,
                 COUNT(DISTINCT race_id) FILTER (started) AS starts,
                 COUNT(DISTINCT race_id) FILTER (finish = 1) AS wins,
                 COUNT(DISTINCT race_id) FILTER (pole) AS poles,
                 COUNT(DISTINCT race_id) FILTER (finish <= 3) AS podiums,
                 COUNT(DISTINCT race_id) FILTER (fastest_lap) AS fastest_laps,
                 COUNT(*) FILTER (status_class = 'DNF') AS dnfs
          FROM rr GROUP BY ALL
        ),
        teams AS (
          SELECT season, 'constructor' AS championship, team_id AS competitor_id,
                 COUNT(DISTINCT race_id) FILTER (started) AS starts,
                 COUNT(*) FILTER (finish = 1) AS wins,
                 COUNT(*) FILTER (pole) AS poles,
                 COUNT(*) FILTER (finish <= 3) AS podiums,
                 COUNT(*) FILTER (fastest_lap) AS fastest_laps,
                 COUNT(*) FILTER (status_class = 'DNF') AS dnfs
          FROM rr WHERE season >= 1958 GROUP BY ALL
        ),
        final AS (
          SELECT s.* FROM mart.standings_by_round s
          JOIN (SELECT season, MAX(round) AS round FROM mart.standings_by_round GROUP BY 1)
            USING (season, round)
        ),
        complete AS (
          SELECT season FROM core.race GROUP BY 1 HAVING bool_and(is_completed)
        )
        SELECT x.*, f.points, f.gross_points, f.position, f.position_text,
               COALESCE(f.excluded, false) AS excluded,
               f.position = 1 AND x.season IN (SELECT season FROM complete) AS champion
        FROM (SELECT * FROM drivers UNION ALL SELECT * FROM teams) x
        LEFT JOIN final f USING (season, championship, competitor_id)
        ORDER BY season, championship, position NULLS LAST
        """
    )
