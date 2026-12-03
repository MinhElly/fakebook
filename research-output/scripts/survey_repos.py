import json
from pathlib import Path

root = Path(r"C:\Code\fakebook\research-output")
manifest = json.loads((root / "inventory" / "fetch-manifest.json").read_text(encoding="utf-8"))

total_skills = 0
for m in manifest:
    p = Path(m["local_path"])
    skill_mds = [f for f in p.rglob("SKILL.md") if ".git" not in f.parts]
    skill_mds_ci = [f for f in p.rglob("*") if f.is_file() and f.name.lower() == "skill.md" and ".git" not in f.parts]
    top = sorted([x.name + ("/" if x.is_dir() else "") for x in p.iterdir() if x.name != ".git"])
    total_skills += len(skill_mds_ci)
    print(f"=== {m['repo_id']} | sha={m['commit_sha'][:8]} | branch={m['default_branch']} | archived={m['archived']} | lic={m['api_license']} ===")
    print(f"  SKILL.md exact={len(skill_mds)} ci={len(skill_mds_ci)} | top={top[:18]}")
    # Check manifests / plugins / agents / commands / workflows
    special = {}
    for pattern in ["plugin.json", "marketplace.json", "AGENTS.md", "CLAUDE.md", "hooks.json", "package.json", "manifest.json"]:
        found = [str(f.relative_to(p)) for f in p.rglob(pattern) if ".git" not in f.parts]
        if found:
            special[pattern] = len(found)
    if special:
        print(f"  manifests: {special}")
    for sub in ["agents", "commands", "plugins", "workflows", "hooks", "skills", "rules", "templates"]:
        found_dirs = [str(d.relative_to(p)) for d in p.rglob(sub) if d.is_dir() and ".git" not in d.parts]
        if found_dirs:
            print(f"  dir '{sub}': {len(found_dirs)} (e.g. {found_dirs[:3]})")
    if len(skill_mds_ci) == 0:
        mds = [str(f.relative_to(p)) for f in p.rglob("*.md") if ".git" not in f.parts][:20]
        print(f"  NO SKILL.md! sample .md: {mds}")

print(f"\nTOTAL SKILL.md (case-insensitive): {total_skills}")
