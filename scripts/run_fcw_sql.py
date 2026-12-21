"""Load the local pilot CSVs into SQLite and run an FCW query."""

import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

from score_fcw_sample import SAMPLE

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


def load_telemetry(connection, rows):
    connection.execute("""
        CREATE TABLE IF NOT EXISTS telemetry (
            scenario_id TEXT NOT NULL,
            time_from_onset_s REAL NOT NULL,
            target_id TEXT NOT NULL,
            in_path INTEGER NOT NULL,
            ego_speed_mps REAL NOT NULL,
            gap_m REAL NOT NULL,
            range_rate_mps REAL NOT NULL,
            PRIMARY KEY (scenario_id, time_from_onset_s)
        )
    """)
    connection.execute("DELETE FROM telemetry")
    connection.executemany("""
        INSERT INTO telemetry VALUES (
            :scenario_id, :time_from_onset_s, :target_id,
            :in_path, :ego_speed_mps, :gap_m, :range_rate_mps
        )
    """, rows)


def main(analysis):
    with closing(sqlite3.connect(":memory:")) as connection:
        with (SAMPLE / "telemetry.csv").open(newline="", encoding="utf-8") as file:
            load_telemetry(connection, csv.DictReader(file))
        connection.execute("""
            CREATE TABLE reference_outcomes (
                scenario_id TEXT PRIMARY KEY,
                reference_contact_s REAL
            )
        """)
        with (SAMPLE / "reference_outcomes.csv").open(newline="", encoding="utf-8") as file:
            connection.executemany("""
                INSERT INTO reference_outcomes VALUES (
                    :scenario_id, NULLIF(:reference_contact_s, '')
                )
            """, csv.DictReader(file))

        query = SQL_DIR / f"fcw_scenario_{analysis}.sql"
        results = connection.execute(query.read_text(encoding="utf-8"))
        with (SAMPLE / f"sql_{analysis}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([column[0] for column in results.description])
            writer.writerows(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", choices=("scorecard", "events"), nargs="?", default="scorecard")
    main(parser.parse_args().analysis)
