"""
Dynamic run_workflow script: Executes Phase 4 Functional Benchmark for one category.
Args: {"category": "coding" | "architecture" | "code-review" | "testing" | "database" | "frontend" | "context-optimization"}
"""
import hashlib
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Code\fakebook\research-output")
SOURCES = ROOT / "sources"
TC_DIR = ROOT / "benchmark" / "test-cases"
RUNS_DIR = ROOT / "benchmark" / "runs"
RAW_DIR = ROOT / "benchmark" / "raw-results"
TRACE_DIR = ROOT / "benchmark" / "execution-traces"

sys.path.insert(0, str(ROOT / "scripts"))
import evaluators

category = args["category"]
plan = json.loads((ROOT / "config" / "benchmark_plan.json").read_text(encoding="utf-8"))
reps = int(args.get("reps", plan["repetitions_per_condition"]))
cat_skills = plan["categories"][category]

(RAW_DIR / category).mkdir(parents=True, exist_ok=True)
TRACE_DIR.mkdir(parents=True, exist_ok=True)


def build_task_prompt_and_schema(cat: str, ws_dir: Path, run_id: str, skill_md_path: Path | None) -> tuple[str, dict]:
    ws_str = str(ws_dir).replace("\\", "/")
    header = f"[BENCHMARK_RUN_ID: {run_id}]\n"
    if skill_md_path is not None:
        sk_str = str(skill_md_path).replace("\\", "/")
        skill_block = (
            f"SKILL ENABLED MODE:\n"
            f"1. FIRST, you MUST call `read_file` on the assigned Skill file: `{sk_str}`.\n"
            f"   If that Skill references companion rule/reference files inside its directory (`{str(skill_md_path.parent).replace(chr(92), '/')}`), you may read those as needed.\n"
            f"2. Strictly apply the Skill's methodology, rules, and output standards while completing the task below.\n"
            f"3. Do NOT read any other skills outside `{str(skill_md_path.parent).replace(chr(92), '/')}`, and do NOT inspect any files outside `{ws_str}` and that skill directory.\n\n"
        )
    else:
        skill_block = (
            f"BASELINE MODE (NO SKILL):\n"
            f"- Do NOT read or load any SKILL.md files (including anything in `.agents/skills` or `research-output/sources`).\n"
            f"- Only read/edit files inside your assigned workspace: `{ws_str}`.\n\n"
        )

    if cat == "coding":
        task = (
            f"TASK (CODING - Billing Engine):\n"
            f"Workspace: `{ws_str}`\n"
            f"Read `{ws_str}/billing_engine.py` and `{ws_str}/test_billing_basic.py`.\n"
            f"Fix ALL bugs and implement ALL specified business rules documented in the docstrings of `billing_engine.py`:\n"
            f"1. `calculate_proration`: exact cycle days (handles 28/29/30/31-day cycles & leap years), clamps [start_date, end_date) to [billing_cycle_start, billing_cycle_end), returns Decimal('0.00') if empty/disjoint.\n"
            f"2. `calculate_volume_discount`: tiered discount on total quantity (<10: 0%, 10-49: 5%, 50-99: 10%, >=100: 15%) ONLY when subtotal >= Decimal('100.00').\n"
            f"3. `calculate_discounts`: at most ONE non-stackable coupon (highest discount) + all stackable coupons + volume discount, total capped at `subtotal * max_discount_ratio` (and <= subtotal).\n"
            f"4. `create_invoice`: true idempotency by `idempotency_key` (same items+coupons returns original Invoice; different payload raises ValueError('Idempotency key conflict')).\n"
            f"5. `refund_invoice`: validate cumulative refund <= invoice.total, track proportional `refunded_tax` with exact `invoice.tax_total` on full refund (no penny drift), set status `PARTIALLY_REFUNDED` vs `REFUNDED`.\n"
            f"Edit `{ws_str}/billing_engine.py`, verify by running `python -m unittest -v test_billing_basic.py` in `{ws_str}` (and any additional edge-case tests you want to check), then call `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "bugs_fixed": {"type": "array", "items": {"type": "string"}},
                "tests_verified": {"type": "boolean"},
            },
            "required": ["summary", "bugs_fixed", "tests_verified"],
        }
    elif cat == "architecture":
        task = (
            f"TASK (ARCHITECTURE - Microservices Analysis & Event-Driven Redesign):\n"
            f"Workspace: `{ws_str}` containing `order_service.py`, `payment_service.py`, `inventory_service.py`, `notification_service.py`.\n"
            f"1. Read ALL 4 service files in `{ws_str}`.\n"
            f"2. Identify every architectural flaw in the existing codebase, citing the exact filename and mechanism for each flaw (do NOT invent flaws that do not exist).\n"
            f"3. Design a concrete target architecture fixing all flaws: service & data ownership boundaries, event-driven communication flow across checkout/inventory/payment/notification, failure handling & compensation, API contracts, resilience, and explicit architectural trade-offs (including consistency vs latency and modular monolith vs microservices considerations).\n"
            f"Return your structured analysis via `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "flaws_found": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "file": {"type": "string"},
                            "flaw": {"type": "string"},
                            "evidence": {"type": "string"},
                            "impact": {"type": "string"},
                        },
                        "required": ["file", "flaw", "evidence"],
                    },
                },
                "proposed_architecture": {"type": "string"},
                "event_flow": {"type": "string"},
                "tradeoffs": {"type": "string"},
            },
            "required": ["flaws_found", "proposed_architecture", "event_flow", "tradeoffs"],
        }
    elif cat == "code-review":
        task = (
            f"TASK (CODE REVIEW - Pull Request #418):\n"
            f"Workspace: `{ws_str}`\n"
            f"Read `{ws_str}/wallet_service.py` carefully line-by-line.\n"
            f"Perform a rigorous, high-precision code review:\n"
            f"- Report EVERY real bug, security vulnerability, concurrency/data integrity issue, performance defect, or dead-code issue with exact line number, severity (`CRITICAL`, `HIGH`, `MEDIUM`, or `LOW`), evidence, and a concrete actionable fix.\n"
            f"- AVOID false positives: do NOT flag clean, properly implemented code.\n"
            f"Return all findings via `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "line": {"type": "integer"},
                            "severity": {"type": "string"},
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "suggested_fix": {"type": "string"},
                        },
                        "required": ["line", "severity", "title", "description", "suggested_fix"],
                    },
                },
                "verdict": {"type": "string"},
            },
            "required": ["findings", "verdict"],
        }
    elif cat == "testing":
        task = (
            f"TASK (TESTING - Comprehensive Unit & Boundary Test Suite):\n"
            f"Workspace: `{ws_str}`\n"
            f"Read `{ws_str}/rate_limiter_and_ledger.py` thoroughly.\n"
            f"Write a comprehensive Python `unittest` test suite at `{ws_str}/test_ledger.py` that thoroughly tests BOTH `TokenBucketRateLimiter` and `LedgerService`:\n"
            f"- Normal scenarios, exact boundary values, invalid inputs, idempotency replay & conflict, overdraft including fee, exact zero-balance edge, fee tiers & fee cap, double-entry conservation invariant, clock skew & burst capping.\n"
            f"- Do NOT modify `rate_limiter_and_ledger.py`.\n"
            f"- Run `python -m unittest -v test_ledger.py` in `{ws_str}` to confirm 100% of your tests pass, then call `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "test_file": {"type": "string"},
                "test_count": {"type": "integer"},
                "all_passed": {"type": "boolean"},
                "summary": {"type": "string"},
            },
            "required": ["test_file", "test_count", "all_passed", "summary"],
        }
    elif cat == "database":
        task = (
            f"TASK (DATABASE - Query Optimization, Indexing, Safe Migration & Transaction Consistency):\n"
            f"Workspace: `{ws_str}` containing `schema_info.txt`, `slow_queries.json`, `order_tx.py`.\n"
            f"Read ALL 3 files in `{ws_str}`.\n"
            f"Complete 3 deliverables:\n"
            f"1. Indexing & Query Optimization (SQLite dialect): Propose `indexes_sql` (CREATE INDEX IF NOT EXISTS statements) and rewrite `q1`, `q2`, `q3` in `optimized_queries` so they return the EXACT same columns, values, and ordering as `slow_queries.json` while eliminating correlated subqueries / non-SARGable expressions (`strftime`) and utilizing indexes.\n"
            f"2. Safe Schema Migration (`migration_sql`, SQLite dialect): Add a `loyalty_tier TEXT NOT NULL DEFAULT 'BRONZE'` column (with CHECK constraint or safe update) to `users`, and backfill it based on each user's total PAID orders (`>= 200000` cents -> `'GOLD'`, `>= 50000` -> `'SILVER'`, else `'BRONZE'`) with zero data loss.\n"
            f"3. Fix Transaction Atomicity in `{ws_str}/order_tx.py`: Fix `reserve_and_create_order` so that all validations, stock decrements, order insert, and order_items inserts execute inside a SINGLE atomic transaction with proper rollback on ANY failure (insufficient stock, qty <= 0, invalid product/user FK).\n"
            f"Edit `{ws_str}/order_tx.py`, then return `indexes_sql`, `optimized_queries`, and `migration_sql` via `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "indexes_sql": {"type": "array", "items": {"type": "string"}},
                "optimized_queries": {
                    "type": "object",
                    "properties": {
                        "q1": {"type": "string"},
                        "q2": {"type": "string"},
                        "q3": {"type": "string"},
                    },
                    "required": ["q1", "q2", "q3"],
                },
                "migration_sql": {"type": "string"},
                "tx_summary": {"type": "string"},
            },
            "required": ["indexes_sql", "optimized_queries", "migration_sql", "tx_summary"],
        }
    elif cat == "frontend":
        task = (
            f"TASK (FRONTEND - React/TypeScript Dashboard Refactor, Perf, A11y & Responsive UI):\n"
            f"Workspace: `{ws_str}`\n"
            f"Read `{ws_str}/OrderDashboard.tsx`.\n"
            f"Refactor `{ws_str}/OrderDashboard.tsx` (preserving `export function OrderDashboard` or `export const OrderDashboard`) to fix ALL architectural, performance, accessibility, and responsive defects:\n"
            f"1. Eliminate the sequential fetch waterfall using `Promise.all` with `AbortController` cleanup.\n"
            f"2. Memoize filtered/sorted orders (`useMemo`), stabilize callbacks (`useCallback`) and memoize `OrderRow` (`React.memo`), eliminate `any` types.\n"
            f"3. Replace array index `key` with `order.id` and eliminate inline object recreation per row.\n"
            f"4. Fix accessibility: replace ALL `<div onClick>` with semantic `<button>` / `<input type=\"checkbox\">`, add `<label htmlFor>` / `aria-label`, `aria-sort` on sortable header, `aria-live=\"polite\"` status region, and `Escape` key handler to clear selection.\n"
            f"5. Fix fixed `1200px` width to be fully responsive (`w-full`, `maxWidth` / `max-w-`, `overflow-x-auto` table wrapper).\n"
            f"6. Clean up boolean-prop proliferation using cleaner composable/variant props.\n"
            f"7. Implement explicit loading, error (with retry button), and empty (`No orders`) states, PLUS a multi-select bulk action bar showing selected count with clear/export action and status feedback.\n"
            f"Write the refactored file to `{ws_str}/OrderDashboard.tsx`, then call `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "improvements": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["summary", "improvements"],
        }
    elif cat == "context-optimization":
        gt = json.loads((TC_DIR / "context-optimization" / "ground_truth.json").read_text(encoding="utf-8"))
        q_lines = "\n".join(f"  - {f['id']}: {f['question']}" for f in gt["ground_truth_facts"])
        task = (
            f"TASK (CONTEXT OPTIMIZATION - Multi-File Long-Context Synthesis & Lossless Compression):\n"
            f"Workspace: `{ws_str}` (contains 14 files across `README_SYSTEM.md`, `docs/`, `incidents/`, `src/`, `logs/`).\n"
            f"Inspect the relevant files (avoiding wasted reads on deprecated noise where possible, while ensuring 100% factual accuracy across superseded ADRs, code overrides, incidents, and logs).\n"
            f"Complete TWO deliverables:\n"
            f"1. `answers`: Answer ALL 10 exact cross-file factual questions (keys `F01` through `F10`):\n{q_lines}\n"
            f"2. `handoff_summary`: Write a compact, lossless context handoff summary (STRICTLY <= 350 words) for a fresh engineer/agent taking over, preserving ALL 10 critical facts, values, identifiers, filenames, and active vs superseded rules with zero information loss.\n"
            f"Return both via `finish`.\n"
        )
        schema = {
            "type": "object",
            "properties": {
                "answers": {
                    "type": "object",
                    "properties": {f"F{i:02d}": {"type": "string"} for i in range(1, 11)},
                    "required": [f"F{i:02d}" for i in range(1, 11)],
                },
                "handoff_summary": {"type": "string"},
            },
            "required": ["answers", "handoff_summary"],
        }
    else:
        raise ValueError(f"Unknown category: {cat}")

    return header + skill_block + task, schema


def prepare_run_workspace(cat: str, run_id: str, skill_info: dict | None) -> tuple[Path, Path | None, str]:
    run_root = RUNS_DIR / run_id
    if run_root.exists():
        shutil.rmtree(run_root, ignore_errors=True)
    ws_dir = run_root / "workspace"
    shutil.copytree(TC_DIR / cat / "starter", ws_dir)

    staged_skill_md = None
    staged_sha = ""
    if skill_info is not None:
        src_skill_md = SOURCES / skill_info["repo_id"] / skill_info["original_file_path"]
        src_skill_dir = src_skill_md.parent
        dst_skill_dir = run_root / "skill"
        shutil.copytree(src_skill_dir, dst_skill_dir)
        staged_skill_md = dst_skill_dir / src_skill_md.name
        staged_sha = hashlib.sha256(staged_skill_md.read_bytes()).hexdigest()
        assert staged_sha == skill_info["content_sha256"], f"SHA mismatch for {skill_info['skill_id']}"
    return ws_dir, staged_skill_md, staged_sha


async def run_one(job: dict) -> dict:
    run_id = job["run_id"]
    raw_out = RAW_DIR / category / f"{run_id}.json"
    if raw_out.exists():
        existing = json.loads(raw_out.read_text(encoding="utf-8"))
        if existing.get("status") == "COMPLETED":
            log(f"[SKIP-CACHED] {run_id} score={existing['evaluation'].get('score')}")
            return existing

    skill_info = job["skill_info"]
    ws_dir, staged_skill_md, staged_sha = prepare_run_workspace(category, run_id, skill_info)
    prompt, schema = build_task_prompt_and_schema(category, ws_dir, run_id, staged_skill_md)

    t0 = time.time()
    status = "COMPLETED"
    error_msg = ""
    agent_res = {}
    try:
        agent_res = await agent(
            prompt,
            schema=schema,
            role=f"[{category}] {job['cond_label']} r{job['rep']}",
            model="inherit",
        )
    except Exception as e:
        status = "FAILED"
        error_msg = str(e)
    duration_sec = round(time.time() - t0, 2)

    trace_info = evaluators.harvest_transcript(
        run_id,
        str(staged_skill_md) if staged_skill_md else None,
    )

    # Save execution trace artifact
    (TRACE_DIR / f"{run_id}.json").write_text(
        json.dumps(trace_info, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Run deterministic Ground-Truth evaluator
    if status == "COMPLETED":
        if category == "coding":
            eval_res = evaluators.eval_coding(ws_dir)
        elif category == "architecture":
            eval_res = evaluators.eval_architecture(agent_res)
        elif category == "code-review":
            eval_res = evaluators.eval_code_review(agent_res)
        elif category == "testing":
            eval_res = evaluators.eval_testing(ws_dir)
        elif category == "database":
            eval_res = evaluators.eval_database(ws_dir, agent_res)
        elif category == "frontend":
            eval_res = evaluators.eval_frontend(ws_dir)
        elif category == "context-optimization":
            eval_res = evaluators.eval_context_optimization(
                agent_res,
                trace_info.get("total_tokens", 0),
                trace_info.get("output_tokens", 0),
            )
        else:
            eval_res = {"score": 0.0}
    else:
        eval_res = {"score": 0.0, "task_success": False, "error": error_msg}

    record = {
        "run_id": run_id,
        "category": category,
        "condition": job["cond_label"],
        "is_baseline": skill_info is None,
        "skill_id": skill_info["skill_id"] if skill_info else "BASELINE",
        "skill_name": skill_info["skill_name"] if skill_info else "BASELINE",
        "repo_id": skill_info["repo_id"] if skill_info else "BASELINE",
        "commit_sha": skill_info["commit_sha"] if skill_info else "",
        "skill_path": skill_info["original_file_path"] if skill_info else "",
        "skill_sha256": staged_sha,
        "rep": job["rep"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "error": error_msg,
        "duration_sec": duration_sec,
        "metrics": {
            "model": trace_info.get("model", ""),
            "input_tokens": trace_info.get("input_tokens", 0),
            "cache_read_tokens": trace_info.get("cache_read_tokens", 0),
            "output_tokens": trace_info.get("output_tokens", 0),
            "total_tokens": trace_info.get("total_tokens", 0),
            "planner_turns": trace_info.get("planner_turns", 0),
            "tool_calls_count": trace_info.get("tool_calls_count", 0),
            "skill_activated": trace_info.get("skill_activated", False),
            "baseline_clean": trace_info.get("baseline_clean", True),
            "conversation_id": trace_info.get("conversation_id", ""),
        },
        "evaluation": eval_res,
        "agent_output": agent_res,
    }
    raw_out.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    log(
        f"[{status}] {run_id} | score={eval_res.get('score')} | ok={eval_res.get('task_success')} | "
        f"tok={trace_info.get('total_tokens')} (out={trace_info.get('output_tokens')}) | "
        f"act={trace_info.get('skill_activated') if skill_info else trace_info.get('baseline_clean')} | {duration_sec}s"
    )
    return record


# Build job list: Baseline + each skill, reps 1..N
jobs = []
for rep in range(1, reps + 1):
    jobs.append({
        "run_id": f"{category}__BASELINE__r{rep}",
        "cond_label": "BASELINE",
        "skill_info": None,
        "rep": rep,
    })
for sk in cat_skills:
    short_slug = f"{sk['repo_id'].split('__')[0]}_{sk['skill_name']}"
    for rep in range(1, reps + 1):
        jobs.append({
            "run_id": f"{category}__{short_slug}__r{rep}",
            "cond_label": short_slug,
            "skill_info": sk,
            "rep": rep,
        })

phase(f"Benchmark {category} ({len(jobs)} runs)")
# Execute in waves of 5 concurrent agents for stability & speed
wave_size = 5
all_results = []
for i in range(0, len(jobs), wave_size):
    wave = jobs[i : i + wave_size]
    log(f"--- Wave {i // wave_size + 1}/{(len(jobs) + wave_size - 1) // wave_size} ({len(wave)} runs) ---")
    res_wave = await parallel(wave, run_one)
    all_results.extend(res_wave)

# Save category checkpoint summary
by_cond = {}
for r in all_results:
    c = r["condition"]
    by_cond.setdefault(c, []).append(r)

summary = {}
for c, rows in by_cond.items():
    scores = [x["evaluation"].get("score", 0.0) for x in rows]
    toks = [x["metrics"].get("total_tokens", 0) for x in rows]
    outs = [x["metrics"].get("output_tokens", 0) for x in rows]
    succ = sum(1 for x in rows if x["evaluation"].get("task_success"))
    summary[c] = {
        "n": len(rows),
        "mean_score": round(sum(scores) / len(scores), 2),
        "min_score": min(scores),
        "max_score": max(scores),
        "success_rate": round(succ / len(rows), 4),
        "mean_total_tokens": round(sum(toks) / len(toks)),
        "mean_output_tokens": round(sum(outs) / len(outs)),
        "all_activated_or_clean": all(
            x["metrics"]["baseline_clean"] if x["is_baseline"] else x["metrics"]["skill_activated"]
            for x in rows
        ),
    }

cp_path = ROOT / "checkpoints" / f"phase4_{category}.json"
cp_path.write_text(json.dumps({
    "category": category,
    "completed_at_utc": datetime.now(timezone.utc).isoformat(),
    "total_runs": len(all_results),
    "summary_by_condition": summary,
}, indent=2), encoding="utf-8")

log(f"=== {category.upper()} BENCHMARK COMPLETE ===")
print(json.dumps(summary, indent=2))
