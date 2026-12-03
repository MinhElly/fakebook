import json
from pathlib import Path

root = Path(r"C:\Code\fakebook\research-output")
val = json.loads((root / "static-analysis" / "validation-results.json").read_text(encoding="utf-8"))
skills = json.loads((root / "inventory" / "skills.json").read_text(encoding="utf-8"))

print("=== INVALID SKILLS ===")
for d in val["details"]:
    if d["status"] == "INVALID":
        print(d)

print("\n=== SAMPLE WARNINGS (first 15) ===")
warns = [d for d in val["details"] if d["status"] == "VALID_WITH_WARNINGS"]
print(f"Total VALID_WITH_WARNINGS: {len(warns)}")
for d in warns[:15]:
    print(f"  {d['skill_id']}: {d['warnings']}")

print("\n=== PONYTAIL SKILLS ===")
for s in skills:
    if s["repo_id"] == "DietrichGebert__ponytail":
        print(f"  {s['original_file_path']} | name={s['skill_name']} | sha={s['content_sha256'][:10]} | body={s['body_sha256'][:10]} | lines={s['line_count']}")

print("\n=== CAVEMAN SKILLS ===")
for s in skills:
    if s["repo_id"] == "JuliusBrussee__caveman":
        print(f"  {s['original_file_path']} | name={s['skill_name']} | mirror={s['intra_repo_mirror_of']} | lines={s['line_count']}")
