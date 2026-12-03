import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Code\fakebook\research-output")
SOURCES = ROOT / "sources"
INVENTORY_DIR = ROOT / "inventory"
STATIC_DIR = ROOT / "static-analysis"
CHECKPOINTS_DIR = ROOT / "checkpoints"

SPEC_ALLOWED_FIELDS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def parse_frontmatter(text: str) -> tuple[bool, dict, str, list[str], str]:
    """Pure-Python YAML frontmatter parser tailored for SKILL.md files.
    Returns (has_fm, data_dict, body, parse_errors, raw_fm).
    """
    errors: list[str] = []
    # Strip UTF-8 BOM if present
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False, {}, text, ["Missing opening YAML frontmatter delimiter '---'"], ""

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            end_idx = i
            break
    if end_idx is None:
        return False, {}, text, ["Missing closing YAML frontmatter delimiter '---'"], ""

    fm_lines = lines[1:end_idx]
    raw_fm = "\n".join(fm_lines)
    body = "\n".join(lines[end_idx + 1 :])

    data: dict = {}
    i = 0
    n = len(fm_lines)
    while i < n:
        line = fm_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not m:
            # Unexpected non-indented line
            errors.append(f"Unparsed frontmatter line {i+2}: {line[:80]}")
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()

        # Block scalar (> , |, >-, |-, >+, |+)
        if val in (">", "|", ">-", "|-", ">+", "|+"):
            block_lines = []
            i += 1
            while i < n and (fm_lines[i].startswith((" ", "\t")) or fm_lines[i].strip() == ""):
                block_lines.append(fm_lines[i])
                i += 1
            # Dedent
            non_empty = [bl for bl in block_lines if bl.strip()]
            indent = min((len(bl) - len(bl.lstrip(" ")) for bl in non_empty), default=0)
            cleaned = [bl[indent:] if len(bl) >= indent else "" for bl in block_lines]
            if val.startswith(">"):
                # Fold lines
                joined = " ".join(c.strip() for c in cleaned if c.strip())
                data[key] = joined
            else:
                data[key] = "\n".join(cleaned).strip()
            continue

        # Nested map or list (empty value followed by indented lines)
        if val == "":
            sub_lines = []
            i += 1
            while i < n and (fm_lines[i].startswith((" ", "\t")) or fm_lines[i].strip() == ""):
                if fm_lines[i].strip() and not fm_lines[i].strip().startswith("#"):
                    sub_lines.append(fm_lines[i])
                i += 1
            if not sub_lines:
                data[key] = ""
            elif sub_lines[0].lstrip().startswith("- "):
                items = []
                for sl in sub_lines:
                    s = sl.lstrip()
                    if s.startswith("- "):
                        items.append(unquote(s[2:].strip()))
                data[key] = items
            elif all(re.match(r"^\s+[A-Za-z0-9_.-]+\s*:", sl) for sl in sub_lines):
                sub_map = {}
                for sl in sub_lines:
                    sm = re.match(r"^\s+([A-Za-z0-9_.-]+)\s*:\s*(.*)$", sl)
                    if sm:
                        sub_map[sm.group(1)] = unquote(sm.group(2).strip())
                data[key] = sub_map
            else:
                # YAML multiline plain scalar starting on next indented line
                data[key] = unquote(" ".join(sl.strip() for sl in sub_lines))
            continue

        # Inline list [a, b, c]
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [unquote(x.strip()) for x in inner.split(",") if x.strip()] if inner else []
            i += 1
            continue

        # Plain or quoted scalar (possibly wrapped onto indented continuation lines)
        scalar_parts = [val]
        i += 1
        while i < n and fm_lines[i].startswith(("  ", "\t")) and not re.match(r"^\s+[A-Za-z0-9_-]+\s*:", fm_lines[i]):
            if fm_lines[i].strip():
                scalar_parts.append(fm_lines[i].strip())
            i += 1
        data[key] = unquote(" ".join(scalar_parts))

    return True, data, body, errors, raw_fm


def unquote(s: str) -> str:
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def detect_repo_license(repo_path: Path, api_license: str | None) -> str:
    if api_license and api_license not in ("NOASSERTION", "None"):
        return api_license
    for cand in ["LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"]:
        f = repo_path / cand
        if f.is_file():
            txt = f.read_text(encoding="utf-8", errors="replace")[:1500]
            if "MIT License" in txt or "Permission is hereby granted, free of charge" in txt:
                return "MIT (from LICENSE file)"
            if "Apache License" in txt:
                return "Apache-2.0 (from LICENSE file)"
            if "Creative Commons Attribution-ShareAlike 4.0" in txt:
                return "CC-BY-SA-4.0 (from LICENSE file)"
            return f"Custom/See {cand}"
    pkg = repo_path / "package.json"
    if pkg.is_file():
        try:
            pj = json.loads(pkg.read_text(encoding="utf-8", errors="replace"))
            if pj.get("license"):
                return f"{pj['license']} (from package.json)"
        except Exception:
            pass
    readme = repo_path / "README.md"
    if readme.is_file():
        txt = readme.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"##\s*License\s*\n+(.{1,250})", txt, re.IGNORECASE)
        if m:
            return f"README: {m.group(1).strip()[:100]}"
    return "NOT_SPECIFIED"


def detect_skill_license(skill_dir: Path, fm: dict, repo_license: str) -> str:
    if fm.get("license"):
        return str(fm["license"])
    for cand in ["LICENSE", "LICENSE.txt", "LICENSE.md"]:
        f = skill_dir / cand
        if f.is_file():
            txt = f.read_text(encoding="utf-8", errors="replace")[:500]
            if "Apache License" in txt:
                return "Apache-2.0 (skill LICENSE.txt)"
            if "MIT License" in txt or "Permission is hereby granted, free of charge" in txt:
                return "MIT (skill LICENSE.txt)"
            if "Proprietary" in txt or "Anthropic" in txt:
                return f"Proprietary/Custom ({cand})"
            return f"See skill {cand}"
    return repo_license


def detect_supported_runtimes(repo_path: Path, skill_dir: Path, fm: dict, text: str) -> list[str]:
    runtimes = set()
    # Repo-level manifests
    markers = {
        ".claude-plugin": "Claude Code",
        ".codex-plugin": "OpenAI Codex",
        ".cursor-plugin": "Cursor",
        ".cursor": "Cursor",
        ".antigravity-plugin": "Antigravity",
        ".agents": "Agent Skills Open Standard",
        ".gemini": "Gemini CLI",
        ".opencode": "OpenCode",
        ".openclaw": "OpenClaw",
        ".devin-plugin": "Devin",
        ".kimi-plugin": "Kimi",
        ".windsurf": "Windsurf",
        ".kiro": "Kiro",
        ".clinerules": "Cline",
    }
    for folder, rt in markers.items():
        if (repo_path / folder).exists():
            runtimes.add(rt)
    if (skill_dir / "agents" / "openai.yaml").exists():
        runtimes.add("OpenAI Codex")
    if not runtimes:
        runtimes.add("Agent Skills Open Standard (SKILL.md)")
    return sorted(runtimes)


def extract_dependencies_and_tools(fm: dict, body: str, skill_dir: Path) -> tuple[list[str], list[str], list[str]]:
    deps = set()
    tools = set()
    mcps = set()

    compat = str(fm.get("compatibility", ""))
    if compat:
        deps.add(f"compatibility: {compat[:160]}")

    allowed = fm.get("allowed-tools") or fm.get("allowed_tools") or fm.get("tools")
    if isinstance(allowed, list):
        for t in allowed:
            tools.add(str(t))
    elif isinstance(allowed, str) and allowed.strip():
        for t in re.split(r"[\s,]+", allowed.strip()):
            if t:
                tools.add(t)

    # Detect explicit CLI / runtime dependencies in body & scripts
    tool_patterns = {
        "git": r"\bgit\s+(?:diff|status|log|branch|checkout|worktree|commit)\b",
        "docker": r"\bdocker(?:\s+compose)?\b",
        "playwright": r"\bplaywright\b",
        "psql/postgres": r"\bpsql\b|\bpostgresql\b|\bsupabase\b",
        "python": r"\bpython3?\b|\bpytest\b|\buv\s+run\b|\bruff\b",
        "node/npm": r"\b(?:npm|pnpm|yarn|npx|node)\s+",
        "maven/gradle": r"\b(?:mvn|mvnw|gradle|gradlew)\b",
        "gh-cli": r"\bgh\s+(?:pr|issue|api|repo)\b",
        "semgrep": r"\bsemgrep\b",
        "codeql": r"\bcodeql\b",
    }
    low = body.lower()
    for name, pat in tool_patterns.items():
        if re.search(pat, low):
            deps.add(name)

    # Detect MCP mentions
    mcp_matches = set(re.findall(r"\bmcp__[a-zA-Z0-9_-]+\b|\b([a-zA-Z0-9_-]+\s+MCP(?:\s+server)?)\b", body, re.IGNORECASE))
    for mm in mcp_matches:
        val = mm if isinstance(mm, str) else mm[0]
        val = val.strip()
        if val and len(val) < 60:
            mcps.add(val)

    # Check scripts in skill_dir
    scripts_dir = skill_dir / "scripts"
    if scripts_dir.is_dir():
        exts = {f.suffix.lower() for f in scripts_dir.rglob("*") if f.is_file()}
        if ".py" in exts:
            deps.add("script:python")
        if ".sh" in exts:
            deps.add("script:bash/sh")
        if ".js" in exts or ".mjs" in exts or ".ts" in exts:
            deps.add("script:node")

    return sorted(deps), sorted(tools), sorted(mcps)[:10]


def validate_skill_spec(skill_dir: Path, rel_path: str, has_fm: bool, fm: dict, parse_errors: list[str], body: str) -> dict:
    errors = list(parse_errors)
    warnings = []

    if not has_fm:
        errors.append("No valid YAML frontmatter found")
    else:
        name = fm.get("name")
        desc = fm.get("description")
        if not name or not isinstance(name, str) or not name.strip():
            errors.append("Missing required frontmatter field: name")
        else:
            if len(name) > 64:
                errors.append(f"name exceeds 64 chars ({len(name)})")
            if not NAME_RE.match(name):
                errors.append(f"name violates lowercase alphanumeric-hyphen rule: '{name}'")
            folder_name = skill_dir.name
            if name != folder_name and rel_path != "SKILL.md":
                warnings.append(f"name '{name}' does not match parent directory '{folder_name}'")

        if not desc or not isinstance(desc, str) or not desc.strip():
            errors.append("Missing required frontmatter field: description")
        else:
            if len(desc) > 1024:
                errors.append(f"description exceeds 1024 chars ({len(desc)})")

        compat = fm.get("compatibility")
        if compat and isinstance(compat, str) and len(compat) > 500:
            errors.append(f"compatibility exceeds 500 chars ({len(compat)})")

        extra_fields = sorted(set(fm.keys()) - SPEC_ALLOWED_FIELDS)
        if extra_fields:
            warnings.append(f"Non-core extension frontmatter fields: {', '.join(extra_fields)}")

    # Check referenced local files in markdown links
    broken_refs = []
    for m in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", body):
        target = m.group(1).strip().split("#")[0].split("?")[0]
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if target.startswith("/") or "{" in target or "<" in target:
            continue
        resolved = (skill_dir / target)
        if not resolved.exists():
            broken_refs.append(target)
    if broken_refs:
        warnings.append(f"Unresolved relative file refs ({len(broken_refs)}): {', '.join(broken_refs[:5])}")

    if errors:
        status = "INVALID"
    elif warnings:
        status = "VALID_WITH_WARNINGS"
    else:
        status = "VALID"

    return {
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "extra_frontmatter_fields": sorted(set(fm.keys()) - SPEC_ALLOWED_FIELDS) if has_fm else [],
        "broken_relative_refs": broken_refs[:10],
    }


def scan_repo_components(repo_meta: dict) -> tuple[list[dict], list[dict], dict]:
    repo_id = repo_meta["repo_id"]
    repo_path = Path(repo_meta["local_path"])
    repo_license = detect_repo_license(repo_path, repo_meta.get("api_license"))

    # Check README for deprecation / distribution notes
    readme_notes = []
    readme_path = repo_path / "README.md"
    if readme_path.is_file():
        rtxt = readme_path.read_text(encoding="utf-8", errors="replace")
        for kw in ["deprecated", "archived", "moved to", "breaking change", "renamed"]:
            if re.search(rf"\b{kw}\b", rtxt, re.IGNORECASE):
                readme_notes.append(f"README mentions '{kw}'")

    components = []
    skills = []

    # 1. Discover all SKILL.md files (case-insensitive)
    # Sort so canonical `skills/` paths come BEFORE `.openclaw/` or `plugins/.../skills/` mirrors
    skill_files = sorted(
        [f for f in repo_path.rglob("*") if f.is_file() and f.name.lower() == "skill.md" and ".git" not in f.parts],
        key=lambda f: (0 if f.relative_to(repo_path).parts[0] == "skills" else 1, f.relative_to(repo_path).as_posix()),
    )
    skill_dirs_set = {f.parent for f in skill_files}

    # Track hashes inside this repo to detect intra-repo mirrors (exact or identical-body adapter)
    seen_hashes_in_repo: dict[str, str] = {}
    seen_body_hashes_in_repo: dict[str, str] = {}

    for sf in skill_files:
        rel_path = sf.relative_to(repo_path).as_posix()
        rel_dir = sf.parent.relative_to(repo_path).as_posix()
        raw_bytes = sf.read_bytes()
        content_hash = sha256_bytes(raw_bytes)
        text = raw_bytes.decode("utf-8", errors="replace")

        has_fm, fm, body, parse_errors, raw_fm = parse_frontmatter(text)
        norm_body = re.sub(r"\s+", " ", body.strip()).encode("utf-8")
        body_hash = sha256_bytes(norm_body)

        # Determine if template/example/root-meta
        parts_lower = [p.lower() for p in Path(rel_path).parts]
        is_template = "template" in parts_lower or "templates" in parts_lower
        is_example = "examples" in parts_lower
        is_root_overview = rel_path == "SKILL.md"

        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", rel_dir if rel_dir != "." else "root").strip("_")
        skill_id = f"{repo_id}__{slug}"

        intra_mirror_of = ""
        mirror_kind = ""
        if content_hash in seen_hashes_in_repo:
            intra_mirror_of = seen_hashes_in_repo[content_hash]
            mirror_kind = "exact_copy"
        elif body_hash in seen_body_hashes_in_repo:
            intra_mirror_of = seen_body_hashes_in_repo[body_hash]
            mirror_kind = "body_identical_adapter"
        else:
            seen_hashes_in_repo[content_hash] = skill_id
            seen_body_hashes_in_repo[body_hash] = skill_id

        # Companion directories inside skill_dir
        sdir = sf.parent
        ref_files = []
        for rname in ["references", "reference", "rules", "docs"]:
            rd = sdir / rname
            if rd.is_dir():
                ref_files.extend([str(x.relative_to(sdir).as_posix()) for x in rd.rglob("*") if x.is_file()])
        script_files = []
        sd = sdir / "scripts"
        if sd.is_dir():
            script_files = [str(x.relative_to(sdir).as_posix()) for x in sd.rglob("*") if x.is_file()]
        asset_files = []
        ad = sdir / "assets"
        if ad.is_dir():
            asset_files = [str(x.relative_to(sdir).as_posix()) for x in ad.rglob("*") if x.is_file()]
        tmpl_files = []
        td = sdir / "templates"
        if td.is_dir():
            tmpl_files = [str(x.relative_to(sdir).as_posix()) for x in td.rglob("*") if x.is_file()]

        deps, req_tools, req_mcp = extract_dependencies_and_tools(fm, body, sdir)
        runtimes = detect_supported_runtimes(repo_path, sdir, fm, text)
        skill_lic = detect_skill_license(sdir, fm, repo_license)

        # Author/owner only from explicit metadata
        author = ""
        meta_field = fm.get("metadata")
        if isinstance(meta_field, dict) and meta_field.get("author"):
            author = str(meta_field["author"])
        elif fm.get("author"):
            author = str(fm["author"])
        else:
            author = f"repo-owner:{repo_meta['owner']} (inferred from repo)"

        validation = validate_skill_spec(sdir, rel_path, has_fm, fm, parse_errors, body)

        comp_type = "Template" if is_template else "Skill"
        components.append({
            "component_id": skill_id,
            "component_type": comp_type,
            "repo_id": repo_id,
            "path": rel_path,
            "name": fm.get("name") or sdir.name,
            "sha256": content_hash,
            "notes": "template" if is_template else ("intra_repo_mirror" if intra_mirror_of else ("example" if is_example else ("root_overview" if is_root_overview else ""))),
        })

        skills.append({
            "skill_id": skill_id,
            "skill_name": str(fm.get("name") or sdir.name),
            "frontmatter_name": str(fm.get("name") or ""),
            "repo_id": repo_id,
            "repo_url": repo_meta["url"],
            "commit_sha": repo_meta["commit_sha"],
            "default_branch": repo_meta["default_branch"],
            "fetched_at_utc": repo_meta["fetched_at_utc"],
            "original_file_path": rel_path,
            "description": str(fm.get("description") or ""),
            "author_owner": author,
            "license": skill_lic,
            "dependencies": deps,
            "required_tools": req_tools,
            "required_mcp": req_mcp,
            "supported_runtime": runtimes,
            "validation_status": validation["status"],
            "validation_errors": validation["errors"],
            "validation_warnings": validation["warnings"],
            "extra_frontmatter_fields": validation["extra_frontmatter_fields"],
            "content_sha256": content_hash,
            "body_sha256": body_hash,
            "line_count": len(text.splitlines()),
            "char_count": len(text),
            "approx_tokens": max(1, len(text) // 4),
            "references_count": len(ref_files),
            "scripts_count": len(script_files),
            "scripts_list": script_files[:15],
            "assets_count": len(asset_files),
            "templates_count": len(tmpl_files),
            "is_template": is_template,
            "is_example": is_example,
            "is_root_overview": is_root_overview,
            "intra_repo_mirror_of": intra_mirror_of,
            "component_type": comp_type,
        })

    # 2. Discover non-Skill components across the repo
    comp_counts = defaultdict(int)
    for c in components:
        comp_counts[c["component_type"]] += 1

    for f in repo_path.rglob("*"):
        if not f.is_file() or ".git" in f.parts:
            continue
        if f.name.lower() == "skill.md":
            continue
        rel = f.relative_to(repo_path).as_posix()
        parts = f.relative_to(repo_path).parts
        parts_l = [p.lower() for p in parts]
        fname_l = f.name.lower()

        ctype = None
        if fname_l in ("plugin.json", "marketplace.json", "manifest.json", "skills.sh.json"):
            ctype = "Plugin"
        elif fname_l in ("hooks.json", "agents.md", "claude.md", "gemini.md", ".mcp.json", "openai.yaml"):
            ctype = "Configuration"
        elif "agents" in parts_l and f.suffix.lower() == ".md":
            ctype = "Agent"
        elif "commands" in parts_l and f.suffix.lower() in (".md", ".toml"):
            ctype = "Command"
        elif "workflows" in parts_l and ".github" not in parts_l and f.suffix.lower() in (".md", ".yaml", ".yml"):
            ctype = "Workflow"
        elif "hooks" in parts_l and f.suffix.lower() in (".sh", ".py", ".js", ".mjs", ".ts", ".ps1", ".json"):
            ctype = "Configuration"
        elif "templates" in parts_l or "template" in parts_l:
            ctype = "Template"
        elif "scripts" in parts_l and f.suffix.lower() in (".py", ".sh", ".js", ".mjs", ".ts", ".ps1"):
            ctype = "Script"
        elif any(x in parts_l for x in ("references", "reference", "rules")) and f.suffix.lower() in (".md", ".mdc", ".txt"):
            ctype = "Reference"

        if ctype:
            comp_counts[ctype] += 1
            components.append({
                "component_id": f"{repo_id}::{ctype.lower()}::{rel}",
                "component_type": ctype,
                "repo_id": repo_id,
                "path": rel,
                "name": f.stem,
                "sha256": "",
                "notes": "",
            })

    repo_summary = {
        "repo_id": repo_id,
        "owner": repo_meta["owner"],
        "name": repo_meta["name"],
        "url": repo_meta["url"],
        "default_branch": repo_meta["default_branch"],
        "commit_sha": repo_meta["commit_sha"],
        "fetched_at_utc": repo_meta["fetched_at_utc"],
        "archived": repo_meta["archived"],
        "license": repo_license,
        "api_stars": repo_meta.get("api_stars"),
        "api_pushed_at": repo_meta.get("api_pushed_at"),
        "skill_md_total": len(skill_files),
        "skill_non_template": sum(1 for s in skills if not s["is_template"]),
        "skill_unique_non_mirror": sum(1 for s in skills if not s["is_template"] and not s["intra_repo_mirror_of"]),
        "agents_count": comp_counts["Agent"],
        "plugins_count": comp_counts["Plugin"],
        "commands_count": comp_counts["Command"],
        "workflows_count": comp_counts["Workflow"],
        "scripts_count": comp_counts["Script"],
        "references_count": comp_counts["Reference"],
        "templates_count": comp_counts["Template"],
        "configs_count": comp_counts["Configuration"],
        "total_components": sum(comp_counts.values()),
        "readme_notes": "; ".join(readme_notes),
    }
    return components, skills, repo_summary


def main():
    manifest = json.loads((INVENTORY_DIR / "fetch-manifest.json").read_text(encoding="utf-8"))
    all_components = []
    all_skills = []
    repo_summaries = []

    for m in manifest:
        if m["clone_status"] != "OK":
            continue
        comps, sks, rsum = scan_repo_components(m)
        all_components.extend(comps)
        all_skills.extend(sks)
        repo_summaries.append(rsum)

    # Write repositories.csv
    repo_fields = list(repo_summaries[0].keys())
    with (INVENTORY_DIR / "repositories.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=repo_fields)
        w.writeheader()
        w.writerows(repo_summaries)

    # Write components.jsonl
    with (INVENTORY_DIR / "components.jsonl").open("w", encoding="utf-8") as f:
        for c in all_components:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    # Write skills.json
    (INVENTORY_DIR / "skills.json").write_text(
        json.dumps(all_skills, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Write skills.csv
    csv_fields = [
        "skill_id", "skill_name", "repo_id", "repo_url", "commit_sha",
        "original_file_path", "component_type", "is_template", "is_example",
        "is_root_overview", "intra_repo_mirror_of", "description", "author_owner",
        "license", "dependencies", "required_tools", "required_mcp",
        "supported_runtime", "validation_status", "line_count", "approx_tokens",
        "references_count", "scripts_count", "assets_count", "content_sha256",
    ]
    with (INVENTORY_DIR / "skills.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        for s in all_skills:
            row = {k: s.get(k, "") for k in csv_fields}
            for lk in ("dependencies", "required_tools", "required_mcp", "supported_runtime"):
                row[lk] = "; ".join(s.get(lk, []))
            w.writerow(row)

    # Write validation-results.json
    val_summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_skill_files": len(all_skills),
        "by_status": {
            "VALID": sum(1 for s in all_skills if s["validation_status"] == "VALID"),
            "VALID_WITH_WARNINGS": sum(1 for s in all_skills if s["validation_status"] == "VALID_WITH_WARNINGS"),
            "INVALID": sum(1 for s in all_skills if s["validation_status"] == "INVALID"),
        },
        "details": [
            {
                "skill_id": s["skill_id"],
                "repo_id": s["repo_id"],
                "path": s["original_file_path"],
                "status": s["validation_status"],
                "errors": s["validation_errors"],
                "warnings": s["validation_warnings"],
                "extra_fields": s["extra_frontmatter_fields"],
            }
            for s in all_skills
        ],
    }
    (STATIC_DIR / "validation-results.json").write_text(
        json.dumps(val_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Save Phase 1 checkpoint
    comp_totals = defaultdict(int)
    for c in all_components:
        comp_totals[c["component_type"]] += 1

    cp = {
        "phase": "PHASE_1_DISCOVERY_AND_INVENTORY",
        "status": "COMPLETED",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "repositories_checked": len(repo_summaries),
        "total_components": len(all_components),
        "components_by_type": dict(comp_totals),
        "total_skill_md_files": len(all_skills),
        "non_template_skills": sum(1 for s in all_skills if not s["is_template"]),
        "unique_non_mirror_skills": sum(1 for s in all_skills if not s["is_template"] and not s["intra_repo_mirror_of"]),
        "validation_summary": val_summary["by_status"],
    }
    (CHECKPOINTS_DIR / "phase1_inventory.json").write_text(
        json.dumps(cp, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("=== PHASE 1 INVENTORY SUMMARY ===")
    print(json.dumps(cp, indent=2))
    print("\nPer-repo breakdown:")
    for r in repo_summaries:
        print(
            f"  {r['repo_id']:52s} | skills={r['skill_md_total']:3d} (uniq={r['skill_unique_non_mirror']:3d}) | "
            f"agents={r['agents_count']:3d} | cmds={r['commands_count']:3d} | plugins={r['plugins_count']:3d} | lic={r['license']}"
        )


if __name__ == "__main__":
    main()
