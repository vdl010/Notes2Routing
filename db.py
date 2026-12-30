import csv
import sqlite3
from pathlib import Path

from .parse import alias_pattern, parse_note

SCHEMA = """
CREATE TABLE work_center (id TEXT PRIMARY KEY, name TEXT NOT NULL, sap_id TEXT NOT NULL);
CREATE TABLE product (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE required_step (
    product_id TEXT NOT NULL REFERENCES product, seq INTEGER NOT NULL,
    work_center_id TEXT NOT NULL REFERENCES work_center, PRIMARY KEY (product_id, seq));
CREATE TABLE operation (
    product_id TEXT NOT NULL REFERENCES product, seq INTEGER NOT NULL,
    work_center_id TEXT NOT NULL REFERENCES work_center,
    setup_min REAL, run_min REAL, note TEXT NOT NULL, line_no INTEGER NOT NULL,
    PRIMARY KEY (product_id, seq));
CREATE TABLE problem (product_id TEXT NOT NULL, message TEXT NOT NULL);
CREATE TABLE material (id TEXT PRIMARY KEY, name TEXT NOT NULL, lead_days INTEGER NOT NULL);
CREATE TABLE bom (product_id TEXT NOT NULL, material_id TEXT NOT NULL, qty_per_piece REAL NOT NULL);
CREATE TABLE stock (item TEXT PRIMARY KEY, qty REAL NOT NULL);
CREATE TABLE demand (product_id TEXT NOT NULL, qty INTEGER NOT NULL, due TEXT NOT NULL);
"""


def rows(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        yield from csv.DictReader(handle)


def load(data: Path, database: str = ":memory:") -> sqlite3.Connection:
    if database != ":memory:":
        Path(database).unlink(missing_ok=True)
    db = sqlite3.connect(database)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)

    aliases = {}
    for row in rows(data / "work_centers.csv"):
        db.execute("INSERT INTO work_center VALUES (:id, :name, :sap_id)", row)
        aliases[row["id"]] = alias_pattern(row["aliases"].split("|"))

    for row in rows(data / "products.csv"):
        db.execute("INSERT INTO product VALUES (:id, :name)", row)
        db.executemany(
            "INSERT INTO required_step VALUES (?, ?, ?)",
            [(row["id"], seq, wc) for seq, wc in enumerate(row["required_steps"].split(), 1)],
        )
        note = data / "notes" / (row["id"] + ".txt")
        if not note.exists():
            continue
        steps, problems = parse_note(note.read_text(encoding="utf-8"), aliases)
        db.executemany(
            "INSERT INTO operation VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (row["id"], seq, s.work_center, s.setup_min, s.run_min, s.text, s.line_no)
                for seq, s in enumerate(steps, 1)
            ],
        )
        db.executemany("INSERT INTO problem VALUES (?, ?)", [(row["id"], p) for p in problems])

    db.executemany("INSERT INTO material VALUES (:id, :name, :lead_days)", rows(data / "materials.csv"))
    db.executemany("INSERT INTO bom VALUES (:product_id, :material_id, :qty_per_piece)", rows(data / "bom.csv"))
    db.executemany("INSERT INTO stock VALUES (:item, :qty)", rows(data / "stock.csv"))
    db.executemany("INSERT INTO demand VALUES (:product_id, :qty, :due)", rows(data / "demand.csv"))
    db.commit()
    return db
