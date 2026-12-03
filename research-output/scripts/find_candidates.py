import json
from pathlib import Path

root = Path(r"C:\Code\fakebook\research-output")
skills = json.loads((root / "inventory" / "skills.json").read_text(encoding="utf-8"))

print("=== wshobson DATABASE / SQL skills ===")
for s in skills:
    if s["repo_id"] == "wshobson__agents" and (s["primary_category"] == "DATABASE" or "sql" in s["skill_name"].lower() or "postgres" in s["skill_name"].lower() or "database" in s["skill_name"].lower()):
        print(f"  [{s['static_quality_score']:4.1f}] {s['classification_status']:18s} | {s['primary_category']:12s} | {s['skill_id']} | {s['skill_name']} | {s['approx_tokens']} tok")

print("\n=== openai__skills IN_SCOPE / PARTIAL ===")
for s in skills:
    if s["repo_id"] == "openai__skills" and s["classification_status"] in ("IN_SCOPE", "PARTIALLY_IN_SCOPE"):
        print(f"  [{s['static_quality_score']:4.1f}] {s['classification_status']:18s} | {s['primary_category']:12s} | {s['skill_id']} | {s['skill_name']} | {s['approx_tokens']} tok")

print("\n=== supabase__agent-skills ===")
for s in skills:
    if s["repo_id"] == "supabase__agent-skills":
        print(f"  [{s['static_quality_score']:4.1f}] {s['classification_status']:18s} | {s['primary_category']:12s} | {s['skill_id']} | {s['skill_name']} | {s['approx_tokens']} tok")

print("\n=== vercel-labs__agent-skills ===")
for s in skills:
    if s["repo_id"] == "vercel-labs__agent-skills":
        print(f"  [{s['static_quality_score']:4.1f}] {s['classification_status']:18s} | {s['primary_category']:12s} | {s['skill_id']} | {s['skill_name']} | {s['approx_tokens']} tok")
