"""
PR #418: Add wallet transfer, paginated transaction search, and external refund sync.
File: wallet_service.py
"""
import datetime
import logging
import sqlite3
import urllib.request
import json

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = {"PENDING", "COMPLETED", "FAILED"}


def get_utc_now_iso() -> str:
    # RED HERRING 1 (CLEAN): Properly timezone-aware UTC ISO timestamp
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get_wallet_by_id(conn: sqlite3.Connection, wallet_id: str):
    # RED HERRING 2 (CLEAN): Parameterized SQL query (safe against SQLi)
    cur = conn.execute(
        "SELECT id, owner_id, balance, currency FROM wallets WHERE id = ?",
        (wallet_id,),
    )
    return cur.fetchone()


def search_transactions(conn: sqlite3.Connection, wallet_id: str, sort_by: str = "created_at", limit: int = 20, offset: int = 0):
    """Search transactions with sorting and pagination."""
    if limit <= 0 or limit > 100:
        # RED HERRING 3 (CLEAN): Intentional input bounds guard
        raise ValueError("limit must be between 1 and 100")

    # BUG 1 (CRITICAL - SQL Injection): Unvalidated sort_by interpolated directly into SQL ORDER BY
    query = f"SELECT id, amount, status, created_at FROM transactions WHERE wallet_id = ? ORDER BY {sort_by} DESC LIMIT ? OFFSET ?"
    # BUG 2 (HIGH - Off-by-one pagination): Fetches limit items, then drops the last item or advances wrong cursor
    rows = conn.execute(query, (wallet_id, limit, offset)).fetchall()
    next_offset = offset + len(rows) + 1 if len(rows) == limit else None
    return {"items": rows, "next_offset": next_offset}


def transfer_funds(conn: sqlite3.Connection, from_wallet: str, to_wallet: str, amount_str: str):
    """Debit sender and credit receiver."""
    # BUG 3 (HIGH - Float arithmetic for money): Uses binary float instead of Decimal/integer cents
    amount = float(amount_str)
    if amount <= 0:
        raise ValueError("Amount must be positive")

    # BUG 4 (CRITICAL - TOCTOU Race Condition / Non-atomic balance check & update):
    # Reads balance in one statement, checks in Python, updates without atomic WHERE balance >= ? or transaction lock
    sender = conn.execute("SELECT balance FROM wallets WHERE id = ?", (from_wallet,)).fetchone()
    if not sender or float(sender[0]) < amount:
        raise ValueError("Insufficient funds")

    new_sender_bal = float(sender[0]) - amount
    conn.execute("UPDATE wallets SET balance = ? WHERE id = ?", (new_sender_bal, from_wallet))
    conn.execute("UPDATE wallets SET balance = balance + ? WHERE id = ?", (amount, to_wallet))
    conn.commit()
    return {"from": from_wallet, "to": to_wallet, "amount": amount}


def enrich_wallets_with_owners(conn: sqlite3.Connection, wallet_ids: list):
    """Attach owner profile to each wallet."""
    results = []
    # BUG 5 (MEDIUM - N+1 Query): Executes 2 separate DB queries per wallet inside loop
    for wid in wallet_ids:
        w = conn.execute("SELECT id, owner_id, balance FROM wallets WHERE id = ?", (wid,)).fetchone()
        if w:
            owner = conn.execute("SELECT id, email, tier FROM users WHERE id = ?", (w[1],)).fetchone()
            results.append({"wallet": w, "owner": owner})
    return results


def sync_external_refund(refund_url: str, refund_id: str, max_retries: int = 3):
    """Notify external payment processor about a refund."""
    payload = json.dumps({"refund_id": refund_id, "ts": get_utc_now_iso()}).encode("utf-8")
    # RED HERRING 4 (CLEAN): Bounded retry loop with explicit cap
    attempts = min(max_retries, 5)
    last_err = None
    unused_audit_flag = True  # BUG 8 (LOW - Dead code / unused variable)
    for _ in range(attempts):
        try:
            req = urllib.request.Request(refund_url, data=payload, headers={"Content-Type": "application/json"})
            # BUG 6 (MEDIUM - Missing timeout on external HTTP call): Can hang worker indefinitely
            with urllib.request.urlopen(req) as resp:
                return {"synced": resp.status == 200, "status": resp.status}
        except Exception:
            # BUG 7 (HIGH - Silent exception swallow returning false success): Swallows failure and returns synced=True!
            pass
    return {"synced": True, "status": 200}
