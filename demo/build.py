"""Rebuild the local demo SQLite databases from the public Datasette instance.

Raw .db downloads are disabled on the source instance, so we reconstruct the
databases from the CSV / SQL API. The aom_units.units.icon column is a BLOB on
the source; the CSV export turns it into a URL pointing at the blob endpoint, so
we re-fetch each blob and store the real image bytes (this is what lets
datasette-render-images show the unit icons inline).

Run with:  uv run --with sqlite-utils demo/build.py
"""

import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = "https://datasette.exe.xyz"
HERE = Path(__file__).parent

# (database, table, use_sql_export?) — streaming CSV breaks on aom_units.units,
# so that one is exported via a SQL query instead.
TABLES = [
    ("earthquakes", "earthquakes", False),
    ("sleep_and_gpa", "students", False),
    ("sleep_and_gpa", "cohort_reference", False),
    ("aom_units", "units", True),
    ("everest", "summit_master", False),
    ("everest", "data_dictionary", False),
]


def fetch(url: str, dest: Path) -> None:
    print(f"  GET {url}")
    with urllib.request.urlopen(url, timeout=180) as r:
        dest.write_bytes(r.read())


def main() -> None:
    for db, table, use_sql in TABLES:
        db_path = HERE / f"{db}.db"
        csv_path = Path(f"/tmp/{db}_{table}.csv")
        if use_sql:
            url = f"{BASE}/{db}.csv?sql=select%20*%20from%20{table}&_size=max"
        else:
            url = f"{BASE}/{db}/{table}.csv?_stream=on"
        print(f"[{db}.{table}]")
        fetch(url, csv_path)
        subprocess.run(
            ["sqlite-utils", "insert", str(db_path), table, str(csv_path), "--csv"],
            check=True,
        )

    # Re-hydrate aom_units.units.icon: the CSV stored blob URLs, swap them for
    # the actual PNG bytes so datasette-render-images can render them.
    print("[aom_units.units] re-fetching icon blobs ...")
    con = sqlite3.connect(HERE / "aom_units.db")
    rows = con.execute("select rowid, icon from units").fetchall()
    ok = 0
    for rowid, icon in rows:
        if isinstance(icon, str) and icon.startswith("http"):
            try:
                with urllib.request.urlopen(icon, timeout=60) as r:
                    data = r.read()
                con.execute(
                    "update units set icon=? where rowid=?",
                    (sqlite3.Binary(data), rowid),
                )
                ok += 1
            except Exception as e:  # noqa: BLE001
                print(f"  icon {rowid} failed: {e}", file=sys.stderr)
    con.commit()
    con.close()
    print(f"  hydrated {ok}/{len(rows)} icons")
    print("done.")


if __name__ == "__main__":
    main()
