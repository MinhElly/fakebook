"""
Buggy inventory reservation & order creation transaction handler (SQLite).
Fix transaction atomicity, rollback on partial failure, and stock consistency!
"""
import sqlite3

def reserve_and_create_order(conn: sqlite3.Connection, user_id: int, line_items: list[tuple[int, int]]) -> int:
    """
    line_items: list of (product_id, qty).
    Must atomically:
    1. Validate every item has qty > 0 and sufficient stock.
    2. Decrement stock for all products.
    3. Insert order with status='PAID' and exact total_cents, plus order_items rows.
    4. If ANY item fails (insufficient stock, invalid product, qty <= 0), ROLL BACK ALL changes
       so ZERO stock is decremented and ZERO order/order_item rows are inserted, and raise ValueError.
    5. Enable/respect foreign key integrity.
    """
    # BUG: Auto-commits mid-way and fails to rollback stock decrements when a later item fails!
    total_cents = 0
    for pid, qty in line_items:
        row = conn.execute("SELECT price_cents, stock FROM products WHERE id = ?", (pid,)).fetchone()
        if not row or row[1] < qty:
            raise ValueError(f"Insufficient stock for product {pid}")
        conn.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid))
        conn.commit()  # Premature commit!
        total_cents += row[0] * qty

    cur = conn.execute(
        "INSERT INTO orders (user_id, status, total_cents, created_at) VALUES (?, 'PAID', ?, '2026-01-01 00:00:00')",
        (user_id, total_cents),
    )
    oid = cur.lastrowid
    for pid, qty in line_items:
        price = conn.execute("SELECT price_cents FROM products WHERE id = ?", (pid,)).fetchone()[0]
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, qty, unit_price_cents) VALUES (?, ?, ?, ?)",
            (oid, pid, qty, price),
        )
    conn.commit()
    return oid
