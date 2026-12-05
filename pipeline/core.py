"""Build the core.* tables in DuckDB from an F1DB SQLite file."""

from __future__ import annotations

from pathlib import Path

import duckdb

from .config import Config

# position_text -> status_class
STATUS_SQL = """
CASE
  WHEN {p}.position_number IS NOT NULL THEN 'Finished'
  WHEN {p}.position_text IN ('DNQ', 'DNPQ') THEN 'DNQ'
  WHEN {p}.position_text IN ('DSQ', 'EX') THEN 'DSQ'
  WHEN {p}.position_text = 'DNP' THEN 'DNP'
  ELSE {p}.position_text
END
"""


def build(con: duckdb.DuckDBPyConnection, f1db_path: Path, cfg: Config) -> None:
    con.execute(f"ATTACH '{f1db_path}' AS f1db (TYPE sqlite, READ_ONLY)")
    con.execute("CREATE SCHEMA IF NOT EXISTS core")

    con.execute(
        "CREATE OR REPLACE TEMP TABLE era_map AS SELECT * FROM (VALUES "
        + ", ".join(
            f"('{e['era_id']}', {int(e['season_from'])}, {int(e['season_to'])})" for e in cfg.eras
        )
        + ") t(era_id, season_from, season_to)"
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE core.race AS
        SELECT r.id AS race_id, r.year AS season, r.round, CAST(r.date AS DATE) AS date,
               r.time, r.grand_prix_id, gp.name AS grand_prix_name, r.official_name,
               r.circuit_id, r.circuit_layout_id, r.laps, r.scheduled_laps,
               r.grand_prix_id = 'indianapolis' AS is_indy500,
               r.sprint_race_date IS NOT NULL OR EXISTS (
                 SELECT 1 FROM f1db.sprint_race_result x WHERE x.race_id = r.id) AS has_sprint,
               EXISTS (SELECT 1 FROM f1db.race_result x WHERE x.race_id = r.id) AS is_completed,
               (SELECT era_id FROM era_map e WHERE r.year BETWEEN e.season_from AND e.season_to)
                 AS era_id
        FROM f1db.race r JOIN f1db.grand_prix gp ON gp.id = r.grand_prix_id
        ORDER BY r.year, r.round
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE core.driver AS
        SELECT id AS driver_id, name, first_name, last_name, full_name,
               abbreviation AS code, permanent_number, gender,
               CAST(date_of_birth AS DATE) AS date_of_birth,
               CAST(date_of_death AS DATE) AS date_of_death,
               nationality_country_id, country_of_birth_country_id
        FROM f1db.driver
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE core.constructor AS
        SELECT id AS constructor_id, name, full_name, country_id FROM f1db.constructor
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE core.constructor_chronology AS
        SELECT constructor_id, position_display_order AS seq, other_constructor_id,
               year_from, year_to
        FROM f1db.constructor_chronology
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE core.engine_manufacturer AS
        SELECT id AS engine_manufacturer_id, name, country_id FROM f1db.engine_manufacturer
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE core.circuit AS
        SELECT id AS circuit_id, name, full_name, type, direction, place_name, country_id,
               latitude, longitude, length, turns
        FROM f1db.circuit
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE core.circuit_layout AS
        SELECT id AS circuit_layout_id, circuit_id, length, turns FROM f1db.circuit_layout
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE core.country AS
        SELECT id AS country_id, alpha2_code, alpha3_code, name, demonym FROM f1db.country
        """
    )

    # Who drove for whom at each race (from the race classification, including DNQ entries).
    con.execute(
        """
        CREATE OR REPLACE TABLE core.entry AS
        SELECT DISTINCT race_id, driver_id, constructor_id, engine_manufacturer_id,
               tyre_manufacturer_id, driver_number
        FROM f1db.race_result
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE core.qualifying AS
        SELECT race_id, driver_id, constructor_id, engine_manufacturer_id,
               position_display_order, position_number, position_text,
               time_millis, q1_millis, q2_millis, q3_millis, laps
        FROM f1db.qualifying_result
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE core.grid AS
        SELECT race_id, 'race' AS session, driver_id, constructor_id, engine_manufacturer_id,
               position_display_order, position_number, position_text,
               position_text = 'PL' AS pit_lane_start,
               qualification_position_number, grid_penalty, grid_penalty_positions
        FROM f1db.starting_grid_position
        UNION ALL
        SELECT race_id, 'sprint', driver_id, constructor_id, engine_manufacturer_id,
               position_display_order, position_number, position_text,
               position_text = 'PL', qualification_position_number, grid_penalty,
               grid_penalty_positions
        FROM f1db.sprint_starting_grid_position
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE core.result AS
        SELECT race_id, 'race' AS session, driver_id, constructor_id, engine_manufacturer_id,
               position_display_order, position_number, position_text,
               {STATUS_SQL.format(p='rr')} AS status_class,
               reason_retired, laps, time_millis, gap_millis, gap_laps,
               CAST(COALESCE(shared_car, 0) AS BOOLEAN) AS shared_car,
               qualification_position_number, grid_position_number, grid_position_text,
               CAST(COALESCE(pole_position, 0) AS BOOLEAN) AS pole_position,
               CAST(COALESCE(fastest_lap, 0) AS BOOLEAN) AS fastest_lap,
               CAST(COALESCE(points, 0) AS DOUBLE) AS official_points
        FROM f1db.race_result rr
        UNION ALL
        SELECT race_id, 'sprint', driver_id, constructor_id, engine_manufacturer_id,
               position_display_order, position_number, position_text,
               {STATUS_SQL.format(p='sr')}, reason_retired, laps, time_millis, gap_millis,
               gap_laps, false, qualification_position_number, grid_position_number,
               grid_position_text, false, false, CAST(COALESCE(points, 0) AS DOUBLE)
        FROM f1db.sprint_race_result sr
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE core.fastest_lap AS
        SELECT race_id, driver_id, constructor_id, engine_manufacturer_id,
               position_display_order, position_number, position_text, lap, time_millis
        FROM f1db.fastest_lap
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE core.official_standing AS
        SELECT r.year AS season, r.round, s.race_id, 'driver' AS championship,
               s.driver_id AS competitor_id, s.driver_id, NULL AS constructor_id,
               NULL AS engine_manufacturer_id, s.position_number, s.position_text,
               CAST(s.points AS DOUBLE) AS points, CAST(COALESCE(s.championship_won, 0) AS BOOLEAN)
                 AS championship_won
        FROM f1db.race_driver_standing s JOIN f1db.race r ON r.id = s.race_id
        UNION ALL
        SELECT r.year, r.round, s.race_id, 'constructor',
               s.constructor_id || ':' || s.engine_manufacturer_id, NULL, s.constructor_id,
               s.engine_manufacturer_id, s.position_number, s.position_text,
               CAST(s.points AS DOUBLE), CAST(COALESCE(s.championship_won, 0) AS BOOLEAN)
        FROM f1db.race_constructor_standing s JOIN f1db.race r ON r.id = s.race_id
        UNION ALL
        SELECT year, NULL, NULL, 'driver', driver_id, driver_id, NULL, NULL,
               position_number, position_text, CAST(points AS DOUBLE),
               CAST(COALESCE(championship_won, 0) AS BOOLEAN)
        FROM f1db.season_driver_standing
        UNION ALL
        SELECT year, NULL, NULL, 'constructor', constructor_id || ':' || engine_manufacturer_id,
               NULL, constructor_id, engine_manufacturer_id, position_number, position_text,
               CAST(points AS DOUBLE), CAST(COALESCE(championship_won, 0) AS BOOLEAN)
        FROM f1db.season_constructor_standing
        """
    )

    _apply_overrides(con, cfg)


def _apply_overrides(con: duckdb.DuckDBPyConnection, cfg: Config) -> None:
    allowed = {"position_number", "position_text", "status_class", "reason_retired", "laps"}
    for o in cfg.overrides:
        season, rnd = (int(x) for x in str(o["race"]).split("-"))
        if o["field"] not in allowed:
            raise ValueError(f"overrides.yaml: field {o['field']!r} not overridable")
        n = con.execute(
            f"""
            UPDATE core.result SET {o['field']} = ?
            WHERE session = ? AND driver_id = ? AND race_id =
              (SELECT race_id FROM core.race WHERE season = ? AND round = ?)
            RETURNING 1
            """,
            [o["value"], o.get("session", "race"), o["driver_id"], season, rnd],
        ).fetchall()
        if not n:
            raise ValueError(f"overrides.yaml: no row matched {o}")
