import sqlite3

CHECKS = (
    """SELECT id, 'no steps found' FROM product
       WHERE id NOT IN (SELECT product_id FROM operation)""",
    """SELECT product_id, 'line ' || line_no || ': no setup time' FROM operation
       WHERE setup_min IS NULL""",
    """SELECT product_id, 'line ' || line_no || ': no time per piece' FROM operation
       WHERE run_min IS NULL""",
    """SELECT r.product_id, 'missing step: ' || w.name
       FROM required_step r JOIN work_center w ON w.id = r.work_center_id
       WHERE NOT EXISTS (SELECT 1 FROM operation o
           WHERE o.product_id = r.product_id AND o.work_center_id = r.work_center_id)""",
    """WITH first_use AS (
           SELECT product_id, work_center_id, MIN(seq) AS seq FROM operation
           GROUP BY product_id, work_center_id)
       SELECT a.product_id, 'wrong order: ' || wa.name || ' must come before ' || wb.name
       FROM required_step a
       JOIN required_step b ON b.product_id = a.product_id AND b.seq > a.seq
       JOIN work_center wa ON wa.id = a.work_center_id
       JOIN work_center wb ON wb.id = b.work_center_id
       JOIN first_use fa ON fa.product_id = a.product_id AND fa.work_center_id = a.work_center_id
       JOIN first_use fb ON fb.product_id = b.product_id AND fb.work_center_id = b.work_center_id
       WHERE fa.seq > fb.seq""",
)


def check(db: sqlite3.Connection) -> None:
    for query in CHECKS:
        db.execute("INSERT INTO problem " + query)
    db.commit()


def good_products(db: sqlite3.Connection):
    return db.execute(
        "SELECT id, name FROM product WHERE id NOT IN (SELECT product_id FROM problem) ORDER BY id"
    ).fetchall()
