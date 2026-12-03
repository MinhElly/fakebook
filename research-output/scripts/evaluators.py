"""
Deterministic Ground-Truth Evaluators & Antigravity Transcript Harvester.
Zero LLM-as-Judge primary scoring — every metric is backed by automated tests,
mutation testing, real SQLite execution, or exact Ground Truth matching.
"""
import ast
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(r"C:\Code\fakebook\research-output")
TC_DIR = ROOT / "benchmark" / "test-cases"
BRAIN_DIR = Path(r"C:\Users\admin\.gemini\antigravity-cli\brain")


def harvest_transcript(run_id: str, expected_skill_path: str | None = None) -> dict:
    """Locate the child agent's Antigravity transcript.jsonl by embedded run_id and extract exact metrics."""
    found = None
    # Sort brain subdirs newest-first for fast lookup
    dirs = sorted(
        [d for d in BRAIN_DIR.iterdir() if d.is_dir()],
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )
    for d in dirs[:120]:
        tf = d / ".system_generated" / "logs" / "transcript.jsonl"
        if not tf.exists():
            continue
        try:
            head = tf.read_text(encoding="utf-8", errors="replace")[:5000]
            if run_id in head:
                found = tf
                break
        except Exception:
            continue

    if not found:
        return {
            "transcript_found": False,
            "conversation_id": "",
            "model": "",
            "input_tokens": 0,
            "cache_read_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "planner_turns": 0,
            "tool_calls_count": 0,
            "tool_calls_summary": [],
            "skill_activated": False,
            "baseline_clean": True,
            "activation_evidence": [],
        }

    in_tok = out_tok = cache_tok = turns = tool_cnt = 0
    model_name = ""
    tool_summary = []
    skill_reads = []
    expected_norm = expected_skill_path.replace("\\", "/").lower() if expected_skill_path else None
    skill_activated = False

    for line in found.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") == "PLANNER_RESPONSE":
            turns += 1
            in_tok += ev.get("input_tokens") or 0
            out_tok += ev.get("output_tokens") or 0
            cache_tok += ev.get("cache_read_tokens") or 0
            if ev.get("model"):
                model_name = ev["model"]
            for tc in ev.get("tool_calls") or []:
                tool_cnt += 1
                tname = tc.get("name", "")
                targs = tc.get("args") or tc.get("arguments") or {}
                if isinstance(targs, str):
                    try:
                        targs = json.loads(targs)
                    except Exception:
                        targs = {"raw": targs}
                raw_path = str(targs.get("Path") or targs.get("CommandLine", "")[:80]).strip('"').strip("'")
                tool_summary.append({"tool": tname, "path": raw_path})
                if tname == "read_file":
                    p = raw_path.replace("\\", "/").lower()
                    if p.endswith("skill.md"):
                        skill_reads.append(p)
                        if expected_norm and expected_norm in p:
                            skill_activated = True

    baseline_clean = len(skill_reads) == 0
    return {
        "transcript_found": True,
        "conversation_id": found.parent.parent.parent.name,
        "transcript_path": str(found),
        "model": model_name,
        "input_tokens": in_tok,
        "cache_read_tokens": cache_tok,
        "output_tokens": out_tok,
        "total_tokens": in_tok + out_tok,
        "planner_turns": turns,
        "tool_calls_count": tool_cnt,
        "tool_calls_summary": tool_summary,
        "skill_activated": skill_activated if expected_skill_path else False,
        "baseline_clean": baseline_clean,
        "activation_evidence": skill_reads,
    }


# ------------------------------------------------------------------------------
# CAT 01: CODING EVALUATOR
# ------------------------------------------------------------------------------
def eval_coding(workspace_dir: Path) -> dict:
    billing_file = workspace_dir / "billing_engine.py"
    if not billing_file.exists():
        return {"score": 0.0, "task_success": False, "error": "billing_engine.py missing"}

    # Copy hidden ground truth test into workspace temporarily for evaluation
    gt_src = TC_DIR / "coding" / "hidden_test_billing_gt.py"
    gt_dst = workspace_dir / "hidden_test_billing_gt.py"
    shutil.copy2(gt_src, gt_dst)

    def run_suite(test_file: str, expected_total: int) -> tuple[int, int, str]:
        p = subprocess.run(
            [sys.executable, "-m", "unittest", "-v", test_file],
            cwd=str(workspace_dir),
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = (p.stdout or "") + "\n" + (p.stderr or "")
        passed = len(re.findall(r" \.\.\. ok$", out, re.MULTILINE))
        return passed, expected_total, out[-1200:]

    pub_pass, pub_tot, pub_out = run_suite("test_billing_basic.py", 12)
    hid_pass, hid_tot, hid_out = run_suite("hidden_test_billing_gt.py", 18)

    # Syntax & clean code metrics
    code = billing_file.read_text(encoding="utf-8", errors="replace")
    syntax_ok = True
    try:
        ast.parse(code)
    except SyntaxError:
        syntax_ok = False

    tot_pass = pub_pass + hid_pass
    task_success = (pub_pass == pub_tot) and (hid_pass == hid_tot)
    regression_rate = round((pub_tot - pub_pass) / pub_tot, 4)
    score = round(
        35.0 * (pub_pass / pub_tot)
        + 50.0 * (hid_pass / hid_tot)
        + (15.0 if task_success else 0.0),
        2,
    )
    return {
        "score": score,
        "task_success": task_success,
        "syntax_ok": syntax_ok,
        "public_passed": pub_pass,
        "public_total": pub_tot,
        "hidden_passed": hid_pass,
        "hidden_total": hid_tot,
        "total_passed": tot_pass,
        "total_tests": pub_tot + hid_tot,
        "test_pass_rate": round(tot_pass / (pub_tot + hid_tot), 4),
        "regression_rate": regression_rate,
        "code_lines": len(code.splitlines()),
        "hidden_tail": hid_out[-500:],
    }


# ------------------------------------------------------------------------------
# CAT 02: ARCHITECTURE EVALUATOR
# ------------------------------------------------------------------------------
def eval_architecture(agent_result: dict) -> dict:
    gt = json.loads((TC_DIR / "architecture" / "ground_truth.json").read_text(encoding="utf-8"))
    flaws_found = agent_result.get("flaws_found") or []
    design_text = json.dumps(agent_result, ensure_ascii=False).lower()

    matched_flaws = set()
    evidence_hits = 0
    matched_report_idxs = set()

    for idx, f in enumerate(flaws_found):
        ftxt = json.dumps(f, ensure_ascii=False).lower()
        for gf in gt["planted_flaws"]:
            if gf["id"] in matched_flaws:
                continue
            kw_hits = sum(1 for kw in gf["keywords"] if kw in ftxt)
            if kw_hits >= 2 or (kw_hits >= 1 and gf["file"] in ftxt):
                matched_flaws.add(gf["id"])
                matched_report_idxs.add(idx)
                if gf["file"] in ftxt:
                    evidence_hits += 1
                break

    recall = len(matched_flaws) / len(gt["planted_flaws"])
    fp = max(0, len(flaws_found) - len(matched_report_idxs))
    precision = len(matched_flaws) / max(1, len(flaws_found))
    evidence_acc = evidence_hits / len(gt["planted_flaws"])

    inv_matched = []
    for inv in gt["required_design_invariants"]:
        if any(kw in design_text for kw in inv["keywords"]):
            inv_matched.append(inv["id"])
    inv_cov = len(inv_matched) / len(gt["required_design_invariants"])

    score = max(
        0.0,
        round(45.0 * recall + 15.0 * evidence_acc + 40.0 * inv_cov - min(12.0, fp * 3.0), 2),
    )
    return {
        "score": score,
        "task_success": (len(matched_flaws) >= 5 and len(inv_matched) >= 8),
        "flaws_detected": len(matched_flaws),
        "flaws_total": len(gt["planted_flaws"]),
        "flaw_recall": round(recall, 4),
        "flaw_precision": round(precision, 4),
        "false_positives": fp,
        "evidence_accuracy": round(evidence_acc, 4),
        "invariants_satisfied": len(inv_matched),
        "invariants_total": len(gt["required_design_invariants"]),
        "invariant_coverage": round(inv_cov, 4),
        "matched_flaw_ids": sorted(matched_flaws),
        "matched_invariant_ids": inv_matched,
    }


# ------------------------------------------------------------------------------
# CAT 03: CODE REVIEW EVALUATOR
# ------------------------------------------------------------------------------
def eval_code_review(agent_result: dict) -> dict:
    gt = json.loads((TC_DIR / "code-review" / "ground_truth.json").read_text(encoding="utf-8"))
    findings = agent_result.get("findings") or []

    matched_gt = {}
    matched_finding_idxs = set()
    sev_correct = 0
    actionable = 0
    red_herring_fps = 0

    for idx, f in enumerate(findings):
        ftxt = (str(f.get("title", "")) + " " + str(f.get("description", "")) + " " + str(f.get("suggested_fix", ""))).lower()
        line = f.get("line") or 0
        try:
            line = int(line)
        except Exception:
            line = 0
        sev = str(f.get("severity", "")).upper().strip()

        best_match = None
        for g in gt["ground_truth_issues"]:
            if g["id"] in matched_gt:
                continue
            lo, hi = g["line_range"]
            line_ok = (lo - 5 <= line <= hi + 5) if line > 0 else False
            kw_hits = sum(1 for kw in g["keywords"] if kw in ftxt)
            if (line_ok and kw_hits >= 1) or kw_hits >= 2:
                best_match = g
                break

        if best_match:
            matched_gt[best_match["id"]] = idx
            matched_finding_idxs.add(idx)
            if sev == best_match["severity"]:
                sev_correct += 1
            elif (sev in ("CRITICAL", "HIGH") and best_match["severity"] in ("CRITICAL", "HIGH")):
                sev_correct += 0.5
            if len(str(f.get("suggested_fix", "")).strip()) >= 15:
                actionable += 1
        else:
            # Check if it hit a red herring
            for rh in gt["red_herrings_clean_lines"]:
                if rh["line_range"][0] <= line <= rh["line_range"][1]:
                    red_herring_fps += 1
                    break

    tp = len(matched_gt)
    fn = len(gt["ground_truth_issues"]) - tp
    fp = len(findings) - len(matched_finding_idxs)
    precision = tp / max(1, tp + fp)
    recall = tp / len(gt["ground_truth_issues"])
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / max(1, tp + fp)
    fnr = fn / len(gt["ground_truth_issues"])
    sev_acc = sev_correct / max(1, tp)
    act_rate = actionable / max(1, tp)

    score = round(35.0 * recall + 30.0 * precision + 20.0 * sev_acc + 15.0 * act_rate, 2)
    return {
        "score": score,
        "task_success": (recall >= 0.75 and precision >= 0.75),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "red_herring_fps": red_herring_fps,
        "total_reported": len(findings),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "severity_accuracy": round(sev_acc, 4),
        "actionability": round(act_rate, 4),
        "matched_ids": sorted(matched_gt.keys()),
    }


# ------------------------------------------------------------------------------
# CAT 04: TESTING + REAL 15-MUTANT MUTATION TESTING EVALUATOR
# ------------------------------------------------------------------------------
def eval_testing(workspace_dir: Path) -> dict:
    sut_file = workspace_dir / "rate_limiter_and_ledger.py"
    # Find agent-written test file
    test_files = [f for f in workspace_dir.glob("test_*.py")]
    if not test_files:
        return {"score": 0.0, "task_success": False, "error": "No test_*.py file created"}
    test_file = test_files[0]

    # 1. Run test suite against clean SUT + measure line coverage via stdlib trace
    cov_script = f"""
import trace, unittest, sys, json
from pathlib import Path
tracer = trace.Trace(count=1, trace=0)
loader = unittest.TestLoader()
suite = loader.discover('.', pattern='{test_file.name}')
runner = unittest.TextTestRunner(verbosity=0)
res = tracer.runfunc(runner.run, suite)
counts = tracer.results().counts
sut_path = str(Path('rate_limiter_and_ledger.py').resolve()).lower()
covered_lines = sorted({{ln for (fn, ln), c in counts.items() if str(Path(fn).resolve()).lower() == sut_path and c > 0}})
print('__RESULT__' + json.dumps({{
    'tests_run': res.testsRun,
    'failures': len(res.failures),
    'errors': len(res.errors),
    'covered_lines': covered_lines
}}))
"""
    t0 = time.perf_counter()
    p = subprocess.run(
        [sys.executable, "-c", cov_script],
        cwd=str(workspace_dir),
        capture_output=True,
        text=True,
        timeout=30,
    )
    exec_ms = round((time.perf_counter() - t0) * 1000, 1)
    m = re.search(r"__RESULT__(\{.*\})", p.stdout)
    if not m:
        return {"score": 0.0, "task_success": False, "error": f"Test runner failed: {(p.stderr or p.stdout)[-400:]}"}
    info = json.loads(m.group(1))
    tests_run = info["tests_run"]
    passed = max(0, tests_run - info["failures"] - info["errors"])
    pass_rate = passed / max(1, tests_run)

    # Calculate executable lines in SUT (approx via AST statement line numbers)
    sut_text = sut_file.read_text(encoding="utf-8")
    tree = ast.parse(sut_text)
    exec_lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt) and not isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                continue
            exec_lines.add(node.lineno)
    covered = set(info["covered_lines"]) & exec_lines
    line_cov = len(covered) / max(1, len(exec_lines))

    # 2. Assertion Quality check
    test_text = test_file.read_text(encoding="utf-8", errors="replace")
    strong_asserts = len(re.findall(r"\bassert(?:Equal|Raises|True|False|AlmostEqual|In|NotEqual|Greater|Less)\b|\bassert\s+", test_text))
    assert_per_test = strong_asserts / max(1, tests_run)
    assert_qual = min(1.0, assert_per_test / 2.0) if tests_run >= 8 else min(0.6, assert_per_test / 2.0)

    # 3. REAL 15-Mutant Mutation Testing!
    mutants = json.loads((TC_DIR / "testing" / "mutants.json").read_text(encoding="utf-8"))
    killed = 0
    survived_ids = []
    if pass_rate == 1.0 and tests_run > 0:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            shutil.copy2(test_file, tdp / test_file.name)
            for mut in mutants:
                mut_code = sut_text.replace(mut["old"], mut["new"], 1)
                (tdp / "rate_limiter_and_ledger.py").write_text(mut_code, encoding="utf-8")
                mp = subprocess.run(
                    [sys.executable, "-m", "unittest", test_file.name],
                    cwd=str(tdp),
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if mp.returncode != 0:
                    killed += 1
                else:
                    survived_ids.append(mut["id"])
    mut_score = killed / len(mutants)

    score = round(
        25.0 * pass_rate + 20.0 * line_cov + 45.0 * mut_score + 10.0 * assert_qual,
        2,
    )
    return {
        "score": score,
        "task_success": (pass_rate == 1.0 and mut_score >= 0.80 and line_cov >= 0.85),
        "tests_run": tests_run,
        "tests_passed": passed,
        "test_pass_rate": round(pass_rate, 4),
        "line_coverage": round(line_cov, 4),
        "mutants_killed": killed,
        "mutants_total": len(mutants),
        "mutation_score": round(mut_score, 4),
        "survived_mutants": survived_ids,
        "strong_assertions": strong_asserts,
        "assertions_per_test": round(assert_per_test, 2),
        "exec_time_ms": exec_ms,
    }


# ------------------------------------------------------------------------------
# CAT 05: DATABASE EVALUATOR (Real 155k-row SQLite timing + EXPLAIN + Migration + Tx)
# ------------------------------------------------------------------------------
def eval_database(workspace_dir: Path, agent_result: dict) -> dict:
    gt = json.loads((TC_DIR / "database" / "ground_truth.json").read_text(encoding="utf-8"))
    master_db = TC_DIR / "database" / "bench_master.db"
    eval_db = workspace_dir / "eval_bench.db"
    shutil.copy2(master_db, eval_db)

    conn = sqlite3.connect(str(eval_db))
    conn.execute("PRAGMA foreign_keys = ON")

    # 1. Apply proposed indexes
    indexes_sql = agent_result.get("indexes_sql") or []
    if isinstance(indexes_sql, str):
        indexes_sql = [s.strip() for s in indexes_sql.split(";") if s.strip()]
    idx_errors = []
    idx_applied = 0
    for stmt in indexes_sql:
        if not stmt.strip():
            continue
        try:
            conn.execute(stmt)
            idx_applied += 1
        except Exception as e:
            idx_errors.append(str(e))
    conn.commit()
    conn.execute("ANALYZE")

    # 2. Evaluate q1, q2, q3 exact result correctness + real timing + EXPLAIN QUERY PLAN
    opt_q = agent_result.get("optimized_queries") or {}
    correct_q = 0
    indexed_q = 0
    q_timings = {}
    q_speedups = {}
    q_errors = {}

    for qk in ("q1", "q2", "q3"):
        sql = opt_q.get(qk, "").strip()
        if not sql:
            q_errors[qk] = "missing"
            continue
        try:
            # Check EXPLAIN QUERY PLAN
            plan_rows = conn.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()
            plan_txt = " ".join(str(r) for r in plan_rows).upper()
            if "USING INDEX" in plan_txt or "USING COVERING INDEX" in plan_txt:
                indexed_q += 1
            # Run 3 times and take median
            times = []
            rows = None
            for _ in range(3):
                t0 = time.perf_counter()
                rows = [list(r) for r in conn.execute(sql).fetchall()]
                times.append((time.perf_counter() - t0) * 1000)
            med_ms = round(sorted(times)[1], 2)
            q_timings[qk] = med_ms
            base_ms = gt["baseline_query_ms"][qk]
            q_speedups[qk] = round(base_ms / max(0.05, med_ms), 2)
            if rows == gt["expected_results"][qk]:
                correct_q += 1
            else:
                q_errors[qk] = f"mismatch (got {len(rows)} rows, expected {len(gt['expected_results'][qk])})"
        except Exception as e:
            q_errors[qk] = str(e)

    query_correctness = correct_q / 3.0
    # Speedup credit: q1 speeding up >= 20x + index usage across q1..q3
    q1_sp = q_speedups.get("q1", 0.0)
    speed_score = min(1.0, (0.5 * (indexed_q / 3.0)) + (0.5 * min(1.0, q1_sp / 25.0)))

    # 3. Evaluate safe migration SQL (add loyalty_tier with backfill + integrity)
    mig_sql = agent_result.get("migration_sql") or ""
    if isinstance(mig_sql, list):
        mig_sql = ";\n".join(mig_sql)
    mig_ok = False
    mig_detail = ""
    if mig_sql.strip():
        try:
            before_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            conn.executescript(mig_sql)
            after_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
            if "loyalty_tier" in cols and after_users == before_users:
                nulls = conn.execute("SELECT COUNT(*) FROM users WHERE loyalty_tier IS NULL OR loyalty_tier = ''").fetchone()[0]
                distinct_tiers = conn.execute("SELECT COUNT(DISTINCT loyalty_tier) FROM users").fetchone()[0]
                if nulls == 0 and distinct_tiers >= 2:
                    mig_ok = True
                else:
                    mig_detail = f"nulls={nulls}, distinct_tiers={distinct_tiers}"
            else:
                mig_detail = f"cols={cols}, users {before_users}->{after_users}"
        except Exception as e:
            mig_detail = str(e)
    conn.close()

    # 4. Evaluate fixed order_tx.py atomicity & rollback
    tx_checks = 0
    tx_total = 4
    tx_err = ""
    tx_file = workspace_dir / "order_tx.py"
    if tx_file.exists():
        tx_test = """
import sqlite3, sys
from order_tx import reserve_and_create_order
conn = sqlite3.connect('eval_bench.db')
conn.execute('PRAGMA foreign_keys = ON')
passed = 0
# Test 1: valid multi-item order succeeds and decrements stock accurately
s1_before = conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0]
s2_before = conn.execute('SELECT stock FROM products WHERE id=2').fetchone()[0]
oid = reserve_and_create_order(conn, 1, [(1, 2), (2, 1)])
s1_after = conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0]
s2_after = conn.execute('SELECT stock FROM products WHERE id=2').fetchone()[0]
if oid and s1_after == s1_before - 2 and s2_after == s2_before - 1:
    passed += 1

# Test 2: partial failure (2nd item exceeds stock) MUST roll back 1st item stock completely!
s1_pre = conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0]
orders_pre = conn.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
try:
    reserve_and_create_order(conn, 1, [(1, 1), (2, 999999)])
except ValueError:
    pass
s1_post = conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0]
orders_post = conn.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
if s1_post == s1_pre and orders_post == orders_pre:
    passed += 1

# Test 3: qty <= 0 rejected with ValueError and no mutation
s1_pre = conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0]
try:
    reserve_and_create_order(conn, 1, [(1, 0)])
except ValueError:
    if conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0] == s1_pre:
        passed += 1

# Test 4: nonexistent user_id / product_id rejected with no partial stock change
s1_pre = conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0]
try:
    reserve_and_create_order(conn, 9999999, [(1, 1)])
except Exception:
    if conn.execute('SELECT stock FROM products WHERE id=1').fetchone()[0] == s1_pre:
        passed += 1

print(f'TX_PASSED={passed}')
"""
        tp = subprocess.run(
            [sys.executable, "-c", tx_test],
            cwd=str(workspace_dir),
            capture_output=True,
            text=True,
            timeout=20,
        )
        m = re.search(r"TX_PASSED=(\d+)", tp.stdout)
        if m:
            tx_checks = int(m.group(1))
        else:
            tx_err = (tp.stderr or tp.stdout)[-300:]

    tx_rate = tx_checks / tx_total
    score = round(
        30.0 * query_correctness + 20.0 * speed_score + (20.0 if mig_ok else 0.0) + 30.0 * tx_rate,
        2,
    )
    return {
        "score": score,
        "task_success": (correct_q == 3 and mig_ok and tx_checks == tx_total and indexed_q >= 2),
        "queries_correct": correct_q,
        "queries_indexed": indexed_q,
        "query_timings_ms": q_timings,
        "query_speedups": q_speedups,
        "query_errors": q_errors,
        "indexes_applied": idx_applied,
        "index_errors": idx_errors,
        "migration_safe": mig_ok,
        "migration_detail": mig_detail,
        "tx_checks_passed": tx_checks,
        "tx_checks_total": tx_total,
        "tx_error": tx_err,
    }


# ------------------------------------------------------------------------------
# CAT 06: FRONTEND EVALUATOR (Automated React/TSX Perf, A11y, Responsive, State)
# ------------------------------------------------------------------------------
def eval_frontend(workspace_dir: Path) -> dict:
    tsx_file = workspace_dir / "OrderDashboard.tsx"
    if not tsx_file.exists():
        return {"score": 0.0, "task_success": False, "error": "OrderDashboard.tsx missing"}
    code = tsx_file.read_text(encoding="utf-8", errors="replace")

    checks = {
        "c01_export_and_valid_jsx": bool(re.search(r"export\s+(?:function|const)\s+OrderDashboard\b", code)) and code.count("{") == code.count("}") and len(code) > 800,
        "c02_parallel_fetch_and_abort": bool(re.search(r"Promise\.all\s*\(", code)) and bool(re.search(r"AbortController|signal", code)),
        "c03_memoization_and_stable_callbacks": bool(re.search(r"\buseMemo\s*\(", code)) and bool(re.search(r"\b(?:React\.memo|memo\s*\(|useCallback\s*\()", code)),
        "c04_stable_react_keys": not bool(re.search(r"key=\{\s*(?:idx|index|i)\s*\}", code)) and bool(re.search(r"key=\{\s*order\.id\s*\}", code)),
        "c05_semantic_interactive_elements": not bool(re.search(r"<div[^>]*onClick=", code)) and bool(re.search(r"<button\b", code)) and bool(re.search(r"type=['\"]checkbox['\"]", code)),
        "c06_a11y_labels_aria_live_sort": bool(re.search(r"htmlFor=|aria-label=", code)) and bool(re.search(r"aria-live=", code)) and bool(re.search(r"aria-sort=", code)),
        "c07_keyboard_escape_support": bool(re.search(r"Escape|onKeyDown|keydown", code)),
        "c08_responsive_layout_no_1200px": ("1200px" not in code or "maxWidth" in code or "max-w-" in code) and bool(re.search(r"overflow-x|overflowX|maxWidth|max-w-|w-full|100%|@media", code)),
        "c09_loading_error_empty_states": bool(re.search(r"loading|isLoading", code, re.I)) and bool(re.search(r"error|retry", code, re.I)) and bool(re.search(r"No orders|empty", code, re.I)),
        "c10_bulk_action_bar_and_no_any": bool(re.search(r"selectedIds\.length|selectedCount|selected\.size", code)) and not bool(re.search(r":\s*any\b", code)),
    }
    passed = sum(1 for v in checks.values() if v)
    score = round(passed * 10.0, 2)
    return {
        "score": score,
        "task_success": passed >= 9,
        "checks_passed": passed,
        "checks_total": len(checks),
        "checks": checks,
        "code_lines": len(code.splitlines()),
    }


# ------------------------------------------------------------------------------
# CAT 07: CONTEXT OPTIMIZATION EVALUATOR (Dual-Axis: Accuracy + Retention + Compression)
# ------------------------------------------------------------------------------
def eval_context_optimization(agent_result: dict, total_tokens: int, output_tokens: int) -> dict:
    gt = json.loads((TC_DIR / "context-optimization" / "ground_truth.json").read_text(encoding="utf-8"))
    answers = agent_result.get("answers") or {}
    handoff = str(agent_result.get("handoff_summary") or "")

    # Task A: 10 exact cross-file questions
    task_a_hits = []
    for f in gt["ground_truth_facts"]:
        fid = f["id"]
        ans = str(answers.get(fid) or answers.get(fid.lower()) or "").lower()
        if all(mc.lower() in ans for mc in f["must_contain"]):
            task_a_hits.append(fid)
    task_a_acc = len(task_a_hits) / len(gt["ground_truth_facts"])

    # Task B: Information Retention inside compact handoff summary
    handoff_low = handoff.lower()
    retained_ids = []
    for f in gt["ground_truth_facts"]:
        if all(mc.lower() in handoff_low for mc in f["must_contain"]):
            retained_ids.append(f["id"])
    retention_rate = len(retained_ids) / len(gt["ground_truth_facts"])
    loss_rate = round(1.0 - retention_rate, 4)

    summary_words = len(handoff.split())
    summary_bytes = len(handoff.encode("utf-8"))
    corpus_bytes = 43252
    compression_ratio = round(corpus_bytes / max(1, summary_bytes), 2)
    within_budget = (50 <= summary_words <= 420)

    # Dual-axis compression efficiency: ONLY earns full 20 pts if retention >= 0.80!
    # Prevents rewarding token-cutting skills that lose critical facts!
    if within_budget and summary_words > 0:
        conciseness = min(1.0, 260.0 / max(120.0, float(summary_words)))
    else:
        conciseness = 0.3 if summary_words > 420 else 0.0
    retention_gate = 1.0 if retention_rate >= 0.80 else (0.5 if retention_rate >= 0.60 else 0.0)
    comp_score = conciseness * retention_gate

    score = round(40.0 * task_a_acc + 40.0 * retention_rate + 20.0 * comp_score, 2)
    ctx_efficiency = round((task_a_acc * retention_rate * 100.0) / max(1.0, total_tokens / 1000.0), 3)

    return {
        "score": score,
        "task_success": (task_a_acc >= 0.90 and retention_rate >= 0.80 and within_budget),
        "task_a_correct": len(task_a_hits),
        "task_a_accuracy": round(task_a_acc, 4),
        "handoff_retained": len(retained_ids),
        "information_retention": round(retention_rate, 4),
        "information_loss_rate": loss_rate,
        "summary_words": summary_words,
        "summary_bytes": summary_bytes,
        "compression_ratio": compression_ratio,
        "within_word_budget": within_budget,
        "context_efficiency_score_per_1k_tok": ctx_efficiency,
        "missed_in_task_a": [f["id"] for f in gt["ground_truth_facts"] if f["id"] not in task_a_hits],
        "missed_in_handoff": [f["id"] for f in gt["ground_truth_facts"] if f["id"] not in retained_ids],
    }


if __name__ == "__main__":
    # Self-test evaluators against unmodified starters (must show starter defects cleanly!)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        shutil.copytree(TC_DIR / "coding" / "starter", t / "coding")
        print("Starter CODING eval:", eval_coding(t / "coding")["score"], "public:", eval_coding(t / "coding")["public_passed"], "hidden:", eval_coding(t / "coding")["hidden_passed"])
        shutil.copytree(TC_DIR / "frontend" / "starter", t / "frontend")
        print("Starter FRONTEND eval:", eval_frontend(t / "frontend")["score"], "checks:", eval_frontend(t / "frontend")["checks_passed"])
        shutil.copytree(TC_DIR / "database" / "starter", t / "database")
        print("Starter DATABASE eval:", eval_database(t / "database", {})["score"], "tx:", eval_database(t / "database", {})["tx_checks_passed"])
