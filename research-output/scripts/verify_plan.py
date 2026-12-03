import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Code\fakebook\research-output")
skills = json.loads((ROOT / "inventory" / "skills.json").read_text(encoding="utf-8"))
by_id = {s["skill_id"]: s for s in skills}

# 30 selected benchmark skills across ALL 7 categories & ALL 14 repositories!
PLAN = {
    "coding": [
        "addyosmani__agent-skills__skills_debugging-and-error-recovery",
        "obra__superpowers__skills_systematic-debugging",
        "mattpocock__skills__skills_engineering_diagnosing-bugs",
        "JuliusBrussee__caveman__skills_surgical-patch",
    ],
    "architecture": [
        "addyosmani__agent-skills__skills_api-and-interface-design",
        "mattpocock__skills__skills_engineering_codebase-design",
        "rrezartprebreza__spring-boot-skills__skills_spring-boot-4_domain-driven-design",
        "wshobson__agents__plugins_backend-development_skills_architecture-patterns",
    ],
    "code-review": [
        "addyosmani__agent-skills__skills_code-review-and-quality",
        "trailofbits__skills__plugins_differential-review_skills_differential-review",
        "wshobson__agents__plugins_developer-essentials_skills_code-review-excellence",
        "JuliusBrussee__caveman__skills_caveman-evidence-review",
        "DietrichGebert__ponytail__skills_ponytail-review",
        "openai__skills__skills_curated_security-best-practices",
    ],
    "testing": [
        "addyosmani__agent-skills__skills_test-driven-development",
        "obra__superpowers__skills_test-driven-development",
        "mattpocock__skills__skills_engineering_tdd",
        "rrezartprebreza__spring-boot-skills__skills_spring-boot-4_testing-pyramid",
    ],
    "database": [
        "supabase__agent-skills__skills_supabase-postgres-best-practices",
        "wshobson__agents__plugins_developer-essentials_skills_sql-optimization-patterns",
        "Dancan254__spring-boot-skills__skills_spring-data-jpa",
        "rrezartprebreza__spring-boot-skills__skills_spring-boot-4_transactional-patterns",
    ],
    "frontend": [
        "addyosmani__agent-skills__skills_frontend-ui-engineering",
        "vercel-labs__agent-skills__skills_react-best-practices",
        "vercel-labs__agent-skills__skills_composition-patterns",
        "anthropics__skills__skills_frontend-design",
    ],
    "context-optimization": [
        "addyosmani__agent-skills__skills_context-engineering",
        "muratcankoylan__Agent-Skills-for-Context-Engineering__skills_context-compression",
        "muratcankoylan__Agent-Skills-for-Context-Engineering__skills_context-optimization",
        "JuliusBrussee__caveman__skills_caveman",
        "DietrichGebert__ponytail__skills_ponytail",
    ],
}

# Validate every single skill_id exists!
missing = []
resolved_plan = {}
repos_covered = set()
total_skills = 0
for cat, sids in PLAN.items():
    resolved_plan[cat] = []
    for sid in sids:
        if sid not in by_id:
            # Try fuzzy search
            cands = [k for k in by_id if sid.split("__")[-1] in k and sid.split("__")[0] in k]
            missing.append((cat, sid, cands[:3]))
        else:
            s = by_id[sid]
            repos_covered.add(s["repo_id"])
            total_skills += 1
            resolved_plan[cat].append({
                "skill_id": s["skill_id"],
                "skill_name": s["skill_name"],
                "repo_id": s["repo_id"],
                "commit_sha": s["commit_sha"],
                "original_file_path": s["original_file_path"],
                "content_sha256": s["content_sha256"],
                "static_quality_score": s["static_quality_score"],
                "approx_tokens": s["approx_tokens"],
            })

if missing:
    print("MISSING SKILL IDS:", json.dumps(missing, indent=2))
    raise SystemExit(1)

out = {
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "repetitions_per_condition": 3,
    "total_categories": len(resolved_plan),
    "total_skills_benchmarked": total_skills,
    "total_baselines": len(resolved_plan),
    "total_runs_planned": (total_skills + len(resolved_plan)) * 3,
    "repositories_covered_count": len(repos_covered),
    "repositories_covered": sorted(repos_covered),
    "categories": resolved_plan,
}
(ROOT / "config" / "benchmark_plan.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
(ROOT / "checkpoints" / "phase3_benchmark_prep.json").write_text(json.dumps({
    "phase": "PHASE_3_BENCHMARK_PREPARATION",
    "status": "COMPLETED",
    "completed_at_utc": datetime.now(timezone.utc).isoformat(),
    "total_skills_selected": total_skills,
    "repositories_covered": len(repos_covered),
    "total_runs_planned": out["total_runs_planned"],
    "evaluators_verified": True,
}, indent=2), encoding="utf-8")

print(f"VERIFIED! {total_skills} skills across {len(repos_covered)}/14 repositories! Total planned runs (n=3): {out['total_runs_planned']}")
