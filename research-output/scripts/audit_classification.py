import json
from collections import defaultdict
from pathlib import Path

root = Path(r"C:\Code\fakebook\research-output")
skills = json.loads((root / "inventory" / "skills.json").read_text(encoding="utf-8"))

# Check rrezartprebreza structure
print("=== rrezartprebreza top dirs inside skills/ ===")
rrez = [s for s in skills if s["repo_id"] == "rrezartprebreza__spring-boot-skills"]
sub = defaultdict(int)
for s in rrez:
    parts = s["original_file_path"].split("/")
    sub["/".join(parts[:2])] += 1
print(dict(sub))

# List all IN_SCOPE skills for CODE_REVIEW, DATABASE, FRONTEND, TESTING, CONTEXT_OPTIMIZATION
for cat in ["CODE_REVIEW", "DATABASE", "FRONTEND", "TESTING", "CONTEXT_OPTIMIZATION", "ARCHITECTURE"]:
    items = [s for s in skills if s["classification_status"] == "IN_SCOPE" and s["primary_category"] == cat]
    print(f"\n=== IN_SCOPE {cat} ({len(items)}) ===")
    for s in sorted(items, key=lambda x: (x["repo_id"], x["skill_name"])):
        print(f"  [{s['static_quality_score']:4.1f}] {s['repo_id']:36s} | {s['skill_name']:34s} | {s['original_file_path']}")
