import argparse
import json
import os
import urllib.error
from pathlib import Path

from .check import check, good_products
from .db import load
from .mrp import plan
from .sap import decimal, opener, routing_payloads, send


def table(header, lines):
    if not lines:
        return ["None."]
    divider = ["---"] * len(header)
    cells = lambda row: (decimal(v) if isinstance(v, float) else str(v) for v in row)
    return ["| " + " | ".join(cells(row)) + " |" for row in [header, divider, *lines]]


def report(db) -> str:
    make, buy, blocked = plan(db)
    problems = db.execute("SELECT product_id, message FROM problem ORDER BY product_id").fetchall()
    sections = [
        ("Good work plans", table(["Product", "Name"], good_products(db))),
        ("Problems to fix", table(["Product", "Problem"], problems)),
        ("Make", table(["Product", "Pieces", "Start", "Due"], make)),
        ("Buy", table(["Material", "kg", "Order by", "Needed"], buy)),
        ("Blocked by a bad plan", table(["Product", "Pieces", "Due"], blocked)),
    ]
    return "\n\n".join(f"## {title}\n\n" + "\n".join(body) for title, body in sections) + "\n"


def send_to_sap(payloads) -> None:
    missing = [name for name in ("SAP_URL", "SAP_USER", "SAP_PASSWORD") if not os.environ.get(name)]
    if missing:
        raise SystemExit("Set " + ", ".join(missing) + " first.")
    try:
        created = send(
            payloads,
            os.environ["SAP_URL"],
            os.environ["SAP_USER"],
            os.environ["SAP_PASSWORD"],
            client=os.environ.get("SAP_CLIENT"),
            http=opener(os.environ.get("SAP_CA_FILE")),
        )
    except urllib.error.HTTPError as error:
        raise SystemExit(f"SAP said {error.code}: {error.read().decode(errors='replace')[:500]}")
    for product, group, routing in created:
        print(f"SAP made routing {group}/{routing} for {product}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="notes2routing")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--send", action="store_true", help="create the routings in SAP")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    db = load(args.data, str(args.out / "factory.db"))
    check(db)
    text = report(db)
    (args.out / "report.md").write_text(text, encoding="utf-8")
    payloads = routing_payloads(db)
    (args.out / "routings.json").write_text(
        json.dumps(payloads, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(text, end="")
    db.close()
    if args.send:
        send_to_sap(payloads)


if __name__ == "__main__":
    main()
