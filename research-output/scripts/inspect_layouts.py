from pathlib import Path

root = Path(r"C:\Code\fakebook\research-output\sources")

for repo in ["mattpocock__skills", "openai__skills", "rrezartprebreza__spring-boot-skills",
             "trailofbits__skills", "wshobson__agents", "addyosmani__agent-skills",
             "JuliusBrussee__caveman", "DietrichGebert__ponytail",
             "muratcankoylan__Agent-Skills-for-Context-Engineering", "anthropics__skills"]:
    p = root / repo
    print(f"=== {repo} ===")
    agent_dirs = [d for d in p.rglob("agents") if d.is_dir() and ".git" not in d.parts][:3]
    for ad in agent_dirs:
        files = [f.name for f in ad.iterdir()][:5]
        print(f"  agents dir {ad.relative_to(p)}: {files}")
    if repo in ["JuliusBrussee__caveman", "DietrichGebert__ponytail",
                "muratcankoylan__Agent-Skills-for-Context-Engineering", "anthropics__skills",
                "mattpocock__skills"]:
        skills = sorted([str(f.relative_to(p)) for f in p.rglob("SKILL.md") if ".git" not in f.parts])
        print(f"  SKILL.md paths ({len(skills)}): {skills[:12]}")
        if len(skills) > 12:
            print(f"    ... tail: {skills[-5:]}")
