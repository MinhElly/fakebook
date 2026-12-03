# Differential Security Review Report: PR #418 (`wallet_service.py`)

## 1. Executive Summary

| Severity | Count |
|----------|-------|
| 🔴 CRITICAL | 2 |
| 🟠 HIGH | 3 |
| 🟡 MEDIUM | 2 |
| 🟢 LOW | 1 |

**Overall Risk:** CRITICAL  
**Recommendation:** REJECT  

**Key Metrics:**
- Files analyzed: 1/1 (100%)
- Test coverage gaps: 6/6 functions (0% test coverage — no test suite present in workspace)
- High-risk functions modified/added: 3 (`search_transactions`, `transfer_funds`, `sync_external_refund`)
- Security regressions detected: N/A (no git baseline available in workspace; reviewed as newly introduced code)

---

## 2. What Changed

**Scope:** PR #418 — Add wallet transfer, paginated transaction search, and external refund sync.  
**Commit Range:** Not available (workspace contains standalone snapshot without `.git` metadata).

| File | Lines | Risk | Blast Radius |
|------|-------|------|--------------|
| `wallet_service.py` | +92 / -0 | HIGH | Public service module API (6 exported functions; external callers outside workspace scope) |

**Total:** +92 lines across 1 file.

**Verified Clean Functions (No Findings):**
- `get_utc_now_iso()` (`wallet_service.py:L16-L18`): Uses timezone-aware `datetime.datetime.now(datetime.timezone.utc).isoformat()`.
- `get_wallet_by_id()` (`wallet_service.py:L21-L27`): Uses properly parameterized SQL query.
- Input bounds check in `search_transactions()` (`wallet_service.py:L32-L34`): Properly validates `1 <= limit <= 100`.
- Retry cap in `sync_external_refund()` (`wallet_service.py:L80`): Properly bounds retries with `min(max_retries, 5)`.

---

## 3. Security & Code Quality Findings

### 🔴 CRITICAL: SQL Injection via Unvalidated `sort_by` in `ORDER BY`

**File:** `wallet_service.py:L37`  
**Blast Radius:** Public query API `search_transactions()` (all callers of paginated transaction search)  
**Test Coverage:** NO  

**Description:**  
`search_transactions()` interpolates the caller-supplied `sort_by` parameter directly into a SQL query string using an f-string (`ORDER BY {sort_by} DESC`) without allowlist validation.

**Attacker Model:**
- **WHO:** Authenticated regular user (or any caller controlling `sort_by`)
- **ACCESS:** Public/API access to transaction search endpoint
- **INTERFACE:** `search_transactions(conn, wallet_id, sort_by, limit, offset)`

**Attack Scenario (Exploitability: EASY):**
1. Attacker invokes `search_transactions(conn, own_wallet_id, sort_by="(CASE WHEN (SELECT substr(email,1,1) FROM users LIMIT 1)='a' THEN amount ELSE created_at END)")`.
2. Unvalidated `sort_by` is interpolated directly into the SQL query at `wallet_service.py:L37`.
3. SQLite evaluates the injected subquery to determine sort order, leaking arbitrary database rows (e.g., other users' balances, emails, or schema from `sqlite_master`) via boolean/order-based blind SQL injection.

**Proof of Concept:**
```python
search_transactions(
    conn,
    wallet_id="w_attacker",
    sort_by="(CASE WHEN (SELECT balance FROM wallets WHERE id='w_victim') > 1000 THEN amount ELSE created_at END)",
)
```

**Recommendation:**
Validate `sort_by` against a strict static allowlist before building the query:
```python
ALLOWED_SORT_COLUMNS = {
    "id": "id",
    "amount": "amount",
    "status": "status",
    "created_at": "created_at",
}

if sort_by not in ALLOWED_SORT_COLUMNS:
    raise ValueError(f"Invalid sort_by column: {sort_by!r}")
order_col = ALLOWED_SORT_COLUMNS[sort_by]
query = f"SELECT id, amount, status, created_at FROM transactions WHERE wallet_id = ? ORDER BY {order_col} DESC LIMIT ? OFFSET ?"
```

---

### 🔴 CRITICAL: TOCTOU Race Condition and Non-Atomic Balance Update (Double-Spend)

**File:** `wallet_service.py:L53` (spans `L53-L60`)  
**Blast Radius:** Core value-transfer function `transfer_funds()`  
**Test Coverage:** NO  

**Description:**  
`transfer_funds()` reads the sender's balance in a `SELECT` query (`L53`), checks sufficiency in Python (`L54`), computes `new_sender_bal` in Python (`L57`), and overwrites the balance with an unconditional `UPDATE wallets SET balance = ? WHERE id = ?` (`L58`), followed by crediting `to_wallet` (`L59`) and calling `conn.commit()` (`L60`). There is no explicit `BEGIN IMMEDIATE` transaction lock, no atomic `WHERE balance >= ?` guard, no `rowcount` verification on either `UPDATE` (so debiting when `to_wallet` does not exist silently destroys funds), no rollback on failure, and no guard against self-transfers (`from_wallet == to_wallet`).

**Attacker Model:**
- **WHO:** Authenticated regular user with a funded wallet
- **ACCESS:** Standard wallet transfer API
- **INTERFACE:** `transfer_funds(conn, from_wallet, to_wallet, amount_str)`

**Attack Scenario (Exploitability: EASY):**
1. Attacker holds `$100` in `from_wallet` and issues two concurrent `transfer_funds(conn, "w_attacker", "w_accomplice", "100")` requests.
2. Both requests execute `SELECT balance` (`L53`) before either commits, both observe `100.0`, and both pass the `L54` check.
3. Both compute `new_sender_bal = 0.0` (`L57`), execute `UPDATE wallets SET balance = 0.0` (`L58`), and each adds `100.0` to `w_accomplice` (`L59`).
4. Result: `w_attacker` is debited `$100` once while `w_accomplice` is credited `$200`, breaking the conservation-of-funds invariant and enabling unbounded double-spending.

**Recommendation:**
Wrap the transfer in an explicit immediate write transaction, perform an atomic conditional debit verifying `rowcount == 1`, verify the credit updated a valid destination wallet, reject self-transfers, and rollback on any error:
```python
if from_wallet == to_wallet:
    raise ValueError("Cannot transfer to the same wallet")

conn.execute("BEGIN IMMEDIATE")
try:
    debit = conn.execute(
        "UPDATE wallets SET balance = balance - ? WHERE id = ? AND balance >= ?",
        (amount, from_wallet, amount),
    )
    if debit.rowcount != 1:
        raise ValueError("Insufficient funds or sender wallet not found")

    credit = conn.execute(
        "UPDATE wallets SET balance = balance + ? WHERE id = ?",
        (amount, to_wallet),
    )
    if credit.rowcount != 1:
        raise ValueError("Destination wallet not found")

    conn.commit()
except Exception:
    conn.rollback()
    raise
```

---

### 🟠 HIGH: Binary Floating-Point Arithmetic for Monetary Calculations

**File:** `wallet_service.py:L47` (also `L54`, `L57`)  
**Blast Radius:** Core value-transfer function `transfer_funds()`  
**Test Coverage:** NO  

**Description:**  
`transfer_funds()` parses `amount_str` with `float(amount_str)` (`L47`) and converts database balances using `float(sender[0])` (`L54`, `L57`). IEEE 754 binary floating-point arithmetic cannot accurately represent base-10 currency amounts (e.g., `0.1 + 0.2 == 0.30000000000000004`), causing cumulative rounding drift and balance corruption. Worse, `float("nan")` silently bypasses both `amount <= 0` (`L48`) and `float(sender[0]) < amount` (`L54`) because all comparisons with `NaN` evaluate to `False`, corrupting both wallet balances to `NaN`/`NULL`.

**Attacker Model:**
- **WHO:** Authenticated user calling `transfer_funds`
- **ACCESS:** Standard wallet transfer API
- **INTERFACE:** `transfer_funds(conn, from_wallet, to_wallet, amount_str="nan")`

**Attack Scenario (Exploitability: EASY):**
1. Attacker calls `transfer_funds(conn, "w_a", "w_b", "nan")`.
2. `float("nan") <= 0` is `False` (passes `L48`); `float(sender[0]) < float("nan")` is `False` (passes `L54`).
3. Both wallets are updated with `NaN` arithmetic, corrupting stored balances permanently.
4. Even under benign usage, repeated decimal transfers accumulate precision errors and break ledger reconciliation.

**Recommendation:**
Use `decimal.Decimal` (or integer minor units / cents), validate finiteness and scale, and reject `NaN`/`Infinity` and non-positive values:
```python
from decimal import Decimal, InvalidOperation

try:
    amount = Decimal(amount_str)
except (InvalidOperation, TypeError) as exc:
    raise ValueError("Invalid amount format") from exc

if not amount.is_finite() or amount <= Decimal("0"):
    raise ValueError("Amount must be a finite positive number")
if amount.as_tuple().exponent < -2:
    raise ValueError("Amount exceeds maximum decimal precision")
```

---

### 🟠 HIGH: Off-by-One Pagination Cursor Skips Records

**File:** `wallet_service.py:L40`  
**Blast Radius:** Public query API `search_transactions()`  
**Test Coverage:** NO  

**Description:**  
`search_transactions()` computes `next_offset = offset + len(rows) + 1 if len(rows) == limit else None`. Because SQL `OFFSET` is 0-indexed, fetching `limit` rows starting at `offset` returns rows at indices `[offset, offset + limit - 1]`. The next unread row is at `offset + len(rows)` (not `offset + len(rows) + 1`). Adding `+ 1` permanently skips one transaction on every page boundary. Additionally, when the total row count is an exact multiple of `limit`, checking `len(rows) == limit` without fetching `limit + 1` rows produces a spurious trailing empty page.

**Impact:**  
Users, auditors, and downstream reconciliation jobs paginating through transaction history silently miss 1 out of every `limit + 1` transactions.

**Recommendation:**
Fetch `limit + 1` rows to accurately determine whether another page exists, return `rows[:limit]`, and advance `next_offset` by `limit` (without `+ 1`):
```python
rows = conn.execute(query, (wallet_id, limit + 1, offset)).fetchall()
has_more = len(rows) > limit
items = rows[:limit]
next_offset = offset + len(items) if has_more else None
return {"items": items, "next_offset": next_offset}
```

---

### 🟠 HIGH: Silent Exception Swallowing Returns False Success in External Refund Sync

**File:** `wallet_service.py:L89` (spans `L89-L92`)  
**Blast Radius:** External payment reconciliation function `sync_external_refund()`  
**Test Coverage:** NO  

**Description:**  
In `sync_external_refund()`, the `except Exception: pass` block (`L89-L91`) silently swallows all network errors, DNS failures, timeouts, and HTTP 4xx/5xx errors (`urllib.error.HTTPError`) without logging or recording `last_err`. Once all retry attempts are exhausted (or if `attempts <= 0`), control falls through to `L92` and returns `{"synced": True, "status": 200}`, falsely reporting that the external refund succeeded.

**Impact:**  
Every failed external refund notification is silently reported as a successful HTTP 200 sync. Failed refunds will never be retried or alerted on, causing unrecoverable ledger/processor divergence and financial loss or customer disputes.

**Recommendation:**
Catch specific exceptions, log each failure, record `last_err`, and return failure (or raise) if all attempts fail:
```python
if attempts <= 0:
    raise ValueError("max_retries must be at least 1")

last_err = None
for attempt in range(1, attempts + 1):
    try:
        req = urllib.request.Request(
            refund_url, data=payload, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            if resp.status == 200:
                return {"synced": True, "status": resp.status}
            last_err = f"Unexpected HTTP status: {resp.status}"
            logger.warning("Refund sync %s attempt %d returned %s", refund_id, attempt, resp.status)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        last_err = str(exc)
        logger.warning("Refund sync %s attempt %d failed: %s", refund_id, attempt, exc)

logger.error("Refund sync %s failed after %d attempts: %s", refund_id, attempts, last_err)
return {"synced": False, "status": None, "error": last_err}
```

---

### 🟡 MEDIUM: N+1 Database Query Pattern in `enrich_wallets_with_owners`

**File:** `wallet_service.py:L68` (queries at `L69` and `L71`)  
**Blast Radius:** Batch enrichment API `enrich_wallets_with_owners()`  
**Test Coverage:** NO  

**Description:**  
`enrich_wallets_with_owners()` iterates over `wallet_ids` and executes two separate SQL queries per wallet (`SELECT ... FROM wallets WHERE id = ?` at `L69` and `SELECT ... FROM users WHERE id = ?` at `L71`), resulting in up to `2N` queries for `N` wallet IDs.

**Impact:**  
Linearly degrades response latency and database throughput as `len(wallet_ids)` grows; large input lists can exhaust DB resources and degrade service availability.

**Recommendation:**
Replace the per-item queries with a single batched `LEFT JOIN` query using parameterized placeholders (chunked if `wallet_ids` may exceed SQLite's parameter limit):
```python
if not wallet_ids:
    return []

placeholders = ",".join("?" for _ in wallet_ids)
rows = conn.execute(
    f"""
    SELECT w.id, w.owner_id, w.balance, u.id, u.email, u.tier
    FROM wallets w
    LEFT JOIN users u ON w.owner_id = u.id
    WHERE w.id IN ({placeholders})
    """,
    tuple(wallet_ids),
).fetchall()
by_id = {
    row[0]: {
        "wallet": (row[0], row[1], row[2]),
        "owner": (row[3], row[4], row[5]) if row[3] is not None else None,
    }
    for row in rows
}
return [by_id[wid] for wid in wallet_ids if wid in by_id]
```

---

### 🟡 MEDIUM: Missing Timeout on Outbound HTTP Request

**File:** `wallet_service.py:L87`  
**Blast Radius:** External payment integration `sync_external_refund()`  
**Test Coverage:** NO  

**Description:**  
`urllib.request.urlopen(req)` is called without a `timeout` argument, falling back to Python's global default (blocking indefinitely).

**Impact:**  
If the external payment processor stalls, drops packets, or responds slowly, the calling worker thread hangs indefinitely, leading to worker pool exhaustion and Denial of Service.

**Recommendation:**
Always specify an explicit timeout on outbound HTTP calls, e.g., `urllib.request.urlopen(req, timeout=5.0)`.

---

### 🟢 LOW: Dead Code / Unused Variable `unused_audit_flag`

**File:** `wallet_service.py:L82`  
**Blast Radius:** Local to `sync_external_refund()`  
**Test Coverage:** NO  

**Description:**  
`unused_audit_flag = True` at `wallet_service.py:L82` is assigned and never referenced anywhere in the function (similarly, `last_err = None` at `L81` is initialized and never read or updated due to the swallowed exception).

**Impact:**  
Dead code clutters security-sensitive payment logic and may mislead maintainers into believing audit logging is enabled when it is not.

**Recommendation:**
Remove `unused_audit_flag` (or implement actual audit logging if required) and wire `last_err` into error reporting as shown in the `L89` fix.

---

## 4. Test Coverage Analysis

**Coverage:** 0% (no test files present in workspace).

| Function | Risk | Test Coverage |
|----------|------|---------------|
| `search_transactions()` | HIGH | None |
| `transfer_funds()` | HIGH | None |
| `sync_external_refund()` | HIGH | None |
| `enrich_wallets_with_owners()` | MEDIUM | None |
| `get_wallet_by_id()` | LOW | None |
| `get_utc_now_iso()` | LOW | None |

**Risk Assessment:** Three HIGH-risk financial/security functions have zero automated test coverage, reinforcing the **REJECT** recommendation.

---

## 5. Blast Radius Analysis

| Function | Internal Callers | External Exposure | Risk | Priority |
|----------|-----------------|-------------------|------|----------|
| `transfer_funds()` | 0 | Public module API | HIGH | P0 |
| `search_transactions()` | 0 | Public module API | HIGH | P0 |
| `sync_external_refund()` | 0 | Public module API | HIGH | P0 |
| `enrich_wallets_with_owners()` | 0 | Public module API | MEDIUM | P1 |
| `get_wallet_by_id()` | 0 | Public module API | LOW | P3 |
| `get_utc_now_iso()` | 1 (`sync_external_refund`) | Public module API | LOW | P3 |

---

## 6. Historical Context & Limitations

- **Git History:** No `.git` repository or baseline commit is present in the workspace; `git blame` and regression analysis against prior commits could not be performed.
- **External Callers:** Only `wallet_service.py` is present in the workspace; transitive callers outside this file could not be enumerated.

---

## 7. Recommendations

### Immediate (Blocking Merge)
- [ ] Fix CRITICAL SQL injection in `search_transactions()` (`wallet_service.py:L37`) via strict column allowlist.
- [ ] Fix CRITICAL TOCTOU double-spend and non-atomic debit/credit in `transfer_funds()` (`wallet_service.py:L53-L60`) using `BEGIN IMMEDIATE`, atomic conditional `UPDATE ... WHERE balance >= ?`, rowcount checks, and rollback handling.
- [ ] Fix HIGH floating-point money arithmetic and `NaN` bypass in `transfer_funds()` (`wallet_service.py:L47`) using `Decimal` or integer minor units.
- [ ] Fix HIGH off-by-one pagination bug in `search_transactions()` (`wallet_service.py:L40`).
- [ ] Fix HIGH silent exception swallowing / false success return in `sync_external_refund()` (`wallet_service.py:L89-L92`).

### Before Production
- [ ] Replace N+1 query loop in `enrich_wallets_with_owners()` (`wallet_service.py:L68-L72`) with a batched `LEFT JOIN` query.
- [ ] Add explicit HTTP timeout to `urllib.request.urlopen()` (`wallet_service.py:L87`).
- [ ] Add unit, concurrency, and adversarial tests covering all functions in `wallet_service.py`.

### Technical Debt
- [ ] Remove dead code `unused_audit_flag` (`wallet_service.py:L82`) and properly utilize `last_err`.

---

## 8. Analysis Methodology

- **Strategy:** DEEP (SMALL codebase — 1 file, 92 lines; 100% line-by-line review).
- **Techniques Applied:** Line-by-line security and correctness audit, invariant checking, adversarial attacker modeling for all HIGH/CRITICAL paths, blast radius estimation, test coverage gap assessment.
- **Limitations:** No git history, test suite, or external caller files exist in the workspace.
- **Confidence:** HIGH for `wallet_service.py` line-by-line findings; N/A for git regression history due to missing `.git` metadata.
