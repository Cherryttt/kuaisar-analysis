"""Run MySQL 8 analysis and compare independent Python aggregates."""
import argparse
import csv
import math
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
PRIVATE = ROOT / "data/private"
PROCESSED = ROOT / "data/processed"
TABLES = {
    "rec_clean": "rec_events",
    "search_results_clean": "search_results",
    "user_features": "user_features",
    "item_features": "item_features",
}


def rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def same(actual, expected, label):
    if actual == "NULL" and expected == "":
        return
    if actual == "NULL" or expected == "" or not math.isclose(
        float(actual), float(expected), rel_tol=1e-10, abs_tol=1e-12
    ):
        raise ValueError(f"{label}: MySQL {actual}, Python {expected}")


def compare(actual, expected, key, aliases=None):
    def indexed(records):
        result = {tuple(row[field] for field in key): row for row in records}
        if len(result) != len(records):
            raise ValueError(f"Duplicate comparison keys for {key}")
        return result

    left, right = indexed(actual), indexed(expected)
    if left.keys() != right.keys():
        raise ValueError(f"Result keys differ for {key}: {left.keys() ^ right.keys()}")
    for index, row in left.items():
        for name, value in row.items():
            if name not in key:
                target = (aliases or {}).get(name, name)
                same(value, right[index][target], f"{index} {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=13308)
    parser.add_argument("--user", default="root")
    args = parser.parse_args()

    def mysql(statement, database=True):
        command = [
            "mysql", "--protocol=TCP", "--host=127.0.0.1", f"--port={args.port}",
            f"--user={args.user}", "--default-character-set=utf8mb4",
            "--local-infile=1", "--batch",
        ]
        if database:
            command.append("kuaisar_analysis")
        result = subprocess.run(
            command, input=("SET SESSION div_precision_increment=16;\n" + statement).encode("utf-8"),
            capture_output=True, cwd=ROOT, check=False,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.decode("utf-8", errors="replace"))
        output = result.stdout.decode("utf-8")
        return list(csv.DictReader(output.splitlines(), delimiter="\t")) if output else []

    def read_sql(name):
        return (SQL / name).read_text(encoding="utf-8")

    expected_daily = rows(PROCESSED / "daily_metrics.csv")
    expected_sources = rows(PROCESSED / "daily_search_sources.csv")
    expected_decomposition = rows(PROCESSED / "decomposition.csv")
    load = read_sql("01_load.sql")
    for stem in TABLES:
        path = PRIVATE / f"{stem}.csv"
        if not path.is_file():
            raise FileNotFoundError(path)
        # Relative LOCAL paths are resolved by the mysql client against cwd.
        load = load.replace(f"__{stem}__", path.relative_to(ROOT).as_posix())
        with path.open("rb") as file:
            newline = r"\r\n" if file.readline().endswith(b"\r\n") else r"\n"
        load = load.replace(f"__newline_{stem}__", newline)

    mysql(read_sql("00_schema.sql"), database=False)
    mysql(load)
    mysql(read_sql("02_views.sql"))
    counts = mysql(" UNION ALL ".join(
        f"SELECT '{stem}' AS source, COUNT(*) AS records FROM {table}"
        for stem, table in TABLES.items()
    ))
    for row in counts:
        with (PRIVATE / f"{row['source']}.csv").open(encoding="utf-8", newline="") as file:
            source_count = sum(1 for _ in csv.reader(file)) - 1
        if int(row["records"]) != source_count:
            raise ValueError(f"Loaded row count mismatch for {row['source']}")
        print(f"{row['source']}: {source_count:,} records")

    results = {}
    for path in sorted(SQL.glob("1[0-7]_*.sql")):
        results[path.stem[:2]] = mysql(path.read_text(encoding="utf-8"))
        print(f"{path.name}: {len(results[path.stem[:2]])} result rows")

    compare(results["10"], expected_daily, ("event_date",), {
        "active_users": "dau",
        "clicked_sessions": "search_clicked_sessions",
        "search_session_click_rate": "search_session_ctr",
        "completed_events": "completions",
        "rec_search_events": "rec_search_flags",
    })
    for row in expected_sources:
        row["search_session_click_rate"] = str(int(row["clicked_sessions"]) / int(row["sessions"]))
    compare(results["11"], expected_sources, ("event_date", "search_source"), {
        "search_sessions": "sessions",
    })
    compare(results["13"], [
        row for row in expected_daily if row["retention_eligible"] == "True"
    ], ("event_date",), {"cohort_users": "dau"})


    if not results["17"] or not expected_decomposition:
        raise ValueError("Decomposition requires two complete adjacent days")
    first, last, delta = (results["17"][0][key] for key in ("prior_date", "current_date_key", "delta"))
    for row in results["17"]:
        if (row.pop("prior_date"), row.pop("current_date_key")) != (
            expected_decomposition[0]["date_0"], expected_decomposition[0]["date_1"]
        ):
            raise ValueError("Largest complete-day adjacent change differs")
        same(row.pop("delta"), delta, "decomposition change")
    compare(results["17"], expected_decomposition, ("search_active_level",), {
        "w0": "weight_0", "w1": "weight_1", "p0": "rate_0", "p1": "rate_1",
        "mix_effect": "structure_contribution", "within_effect": "within_contribution",
    })
    summed = math.fsum(float(row["total_contribution"]) for row in results["17"])
    same(str(summed), delta, "sum of contributions")
    print(f"Decomposition total: {summed:+.12f} ({first} to {last})")
    print("PASS: Python and MySQL daily metrics, search sources, retention and decomposition agree.")


if __name__ == "__main__":
    main()
