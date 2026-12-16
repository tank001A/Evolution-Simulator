import json
import os
import sqlite3
from datetime import datetime

from run_data_handling.run_data import RunData

SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "schema.sql")

# the query that compares two runs: three tables joined, aggregate functions, and parameters
COMPARE_QUERY = (
    "SELECT r.run_id, s.name, AVG(rs.population) AS mean_population, "
    "MAX(rs.population) AS peak_population "
    "FROM run AS r "
    "JOIN run_sample AS rs ON rs.run_id = r.run_id "
    "JOIN species AS s ON s.species_id = rs.species_id "
    "WHERE r.run_id IN (?, ?) "
    "GROUP BY r.run_id, s.name "
    "ORDER BY s.name, r.run_id"
)


def open_database(path):
    connection = sqlite3.connect(path)

    # SQLite only enforces foreign keys when this is switched on for every connection
    connection.execute("PRAGMA foreign_keys = ON")

    with open(SCHEMA_FILE, "r", encoding="utf-8") as file:
        connection.executescript(file.read())

    return connection


def ensure_preset(connection, name):
    row = connection.execute("SELECT preset_id FROM preset WHERE name = ?", (name,)).fetchone()

    if row is not None:
        return row[0]

    cursor = connection.execute(
        "INSERT INTO preset (name, habitat_type, avg_temperature, avg_cloud_cover, start_nutrients, start_soil) "
        "VALUES (?, 'arena', 18, 70, 0, 0)",
        (name,)
    )

    return cursor.lastrowid


def save_run(connection, data, preset_name="Open arena", sample_every=10):
    # all the inserts happen in one transaction, so a failure leaves nothing half saved
    with connection:
        preset_id = ensure_preset(connection, preset_name)

        cursor = connection.execute(
            "INSERT INTO run (name, preset_id, mode, seed, started_at, ticks_run) VALUES (?, ?, 'none', ?, ?, ?)",
            (data.name, preset_id, data.seed, datetime.now().isoformat(timespec="seconds"), data.tick)
        )
        run_id = cursor.lastrowid

        for design in data.species:
            species_id = "custom-" + design["name"]
            traits = design["traits"]

            connection.execute(
                "INSERT OR IGNORE INTO species (species_id, name, kind, speed, vision, size, efficiency, is_custom) "
                "VALUES (?, ?, 'animal', ?, ?, ?, ?, 1)",
                (species_id, design["name"], traits["speed"], traits["vision"], traits["size"], traits["efficiency"])
            )

            connection.execute(
                "INSERT INTO run_species (run_id, species_id, start_population) VALUES (?, ?, ?)",
                (run_id, species_id, design["count"])
            )

        last_tick = max((row["tick"] for row in data.history), default=0)

        for row in data.history:
            if row["tick"] % sample_every == 0 or row["tick"] == last_tick:
                connection.execute(
                    "INSERT INTO run_sample (run_id, species_id, tick, population, mean_speed, mean_vision, mean_efficiency) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (run_id, "custom-" + row["species"], row["tick"], row["population"],
                     row["mean_speed"], row["mean_vision"], row["mean_efficiency"])
                )

        for event in data.events:
            connection.execute(
                "INSERT INTO event_log (run_id, tick, category, cause, effect) VALUES (?, ?, ?, ?, ?)",
                (run_id, event["tick"], event["category"], event["cause"], event["effect"])
            )

        for change in data.setting_changes:
            connection.execute(
                "INSERT INTO setting_change (run_id, tick, parameter, old_value, new_value) VALUES (?, ?, ?, ?, ?)",
                (run_id, change["tick"], change["parameter"], change["old"], change["new"])
            )

        connection.execute(
            "INSERT INTO saved_state (run_id, slot, saved_at, state_json) VALUES (?, 'final', ?, ?)",
            (run_id, datetime.now().isoformat(timespec="seconds"), json.dumps(data.to_dict()))
        )

    return run_id


def list_runs(connection):
    return connection.execute(
        "SELECT run_id, name, started_at, ticks_run FROM run ORDER BY run_id"
    ).fetchall()


def load_run(connection, run_id):
    row = connection.execute(
        "SELECT state_json FROM saved_state WHERE run_id = ? AND slot = 'final'", (run_id,)
    ).fetchone()

    if row is None:
        raise ValueError(f"There is no saved run number {run_id}.")

    return RunData(json.loads(row[0]))


def compare_runs_sql(connection, first_id, second_id):
    return connection.execute(COMPARE_QUERY, (first_id, second_id)).fetchall()
