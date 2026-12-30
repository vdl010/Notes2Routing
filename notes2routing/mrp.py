import math
import sqlite3
from datetime import date, timedelta
from typing import NamedTuple

SHIFT_MIN = 480


class Make(NamedTuple):
    product: str
    qty: int
    start: date
    due: date


class Buy(NamedTuple):
    material: str
    qty: float
    order_by: date
    needed: date


def workdays_before(day: date, count: int) -> date:
    while count > 0:
        day -= timedelta(days=1)
        if day.weekday() < 5:
            count -= 1
    return day


def take(stock: dict, item: str, wanted: float) -> float:
    """Use stock for a need and return what is still short."""
    used = min(wanted, stock.get(item, 0))
    stock[item] = stock.get(item, 0) - used
    return wanted - used


def plan(db: sqlite3.Connection):
    stock = dict(db.execute("SELECT item, qty FROM stock"))
    bad = {row[0] for row in db.execute("SELECT product_id FROM problem")}
    make, buy, blocked = [], [], []
    demand = db.execute("SELECT product_id, qty, due FROM demand ORDER BY due, product_id").fetchall()
    for product, qty, due_text in demand:
        due = date.fromisoformat(due_text)
        net = int(take(stock, product, qty))
        if net == 0:
            continue
        if product in bad:
            blocked.append((product, net, due))
            continue
        (work,) = db.execute(
            "SELECT SUM(setup_min + ? * run_min) FROM operation WHERE product_id = ?", (net, product)
        ).fetchone()
        start = workdays_before(due, math.ceil(work / SHIFT_MIN))
        make.append(Make(product, net, start, due))
        parts = db.execute(
            """SELECT b.material_id, b.qty_per_piece, m.lead_days
               FROM bom b JOIN material m ON m.id = b.material_id WHERE b.product_id = ?""",
            (product,),
        )
        for material, per_piece, lead_days in parts:
            short = round(take(stock, material, net * per_piece), 2)
            if short > 0:
                buy.append(Buy(material, short, workdays_before(start, lead_days), start))
    return make, buy, blocked
