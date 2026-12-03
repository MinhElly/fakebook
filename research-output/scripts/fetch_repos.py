import json
import os
import subprocess
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

REPOS = [
    ("addyosmani", "agent-skills"),
    ("obra", "superpowers"),
    ("mattpocock", "skills"),
    ("anthropics", "skills"),
    ("trailofbits", "skills"),
    ("wshobson", "agents"),
    ("vercel-labs", "agent-skills"),
    ("supabase", "agent-skills"),
    ("openai", "skills"),
    ("rrezartprebreza", "spring-boot-skills"),
    ("Dancan254", "spring-boot-skills"),
    ("DietrichGebert", "ponytail"),
    ("muratcankoylan", "Agent-Skills-for-Context-Engineering"),
    ("JuliusBrussee", "caveman"),
]

ROOT = Path(r"C:\Code\fakebook\research-output")
SOURCES_DIR = ROOT / "sources"
API_DIR = ROOT / "inventory" / "github-api"
CONFIG_DIR = ROOT / "config"


def fetch_url(url: str, headers: dict | None = None) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "agent-skill-research/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as e:
        return -1, str(e)


def run_git(args: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    p = subprocess.run(
        ["git"] + args,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main():
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    API_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Fetch official specification
    spec_path = CONFIG_DIR / "agentskills-specification.html"
    if not spec_path.exists():
        status, body = fetch_url("https://agentskills.io/specification")
        if status == 200:
            spec_path.write_text(body, encoding="utf-8")
            print(f"[SPEC] Saved specification ({len(body)} bytes)")
        else:
            print(f"[SPEC] Warning: status={status}")

    manifest = []
    for owner, name in REPOS:
        repo_id = f"{owner}__{name}"
        url = f"https://github.com/{owner}/{name}.git"
        web_url = f"https://github.com/{owner}/{name}"
        dest = SOURCES_DIR / repo_id
        fetched_at = datetime.now(timezone.utc).isoformat()

        # Fetch GitHub API metadata
        api_file = API_DIR / f"{repo_id}.json"
        api_meta = {}
        if api_file.exists():
            try:
                api_meta = json.loads(api_file.read_text(encoding="utf-8"))
            except Exception:
                api_meta = {}
        if not api_meta or "id" not in api_meta:
            api_headers = {
                "User-Agent": "agent-skill-research/1.0",
                "Accept": "application/vnd.github+json",
            }
            token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            if token:
                api_headers["Authorization"] = f"Bearer {token}"
            status, body = fetch_url(f"https://api.github.com/repos/{owner}/{name}", api_headers)
            if status == 200:
                api_file.write_text(body, encoding="utf-8")
                api_meta = json.loads(body)
            else:
                print(f"[API] {repo_id}: HTTP {status}")

        # Clone repo (shallow)
        clone_status = "OK"
        clone_error = ""
        if not (dest / ".git").exists():
            rc, out, err = run_git(["clone", "--depth", "1", url, str(dest)])
            if rc != 0:
                clone_status = "FAILED"
                clone_error = err
                print(f"[CLONE FAIL] {repo_id}: {err}")
            else:
                print(f"[CLONED] {repo_id}")
        else:
            print(f"[EXISTS] {repo_id}")

        commit_sha = ""
        default_branch = api_meta.get("default_branch", "")
        if (dest / ".git").exists():
            rc, sha, _ = run_git(["rev-parse", "HEAD"], cwd=dest)
            if rc == 0:
                commit_sha = sha
            rc, branch, _ = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=dest)
            if rc == 0 and branch and branch != "HEAD" and not default_branch:
                default_branch = branch

        lic = None
        if isinstance(api_meta.get("license"), dict):
            lic = api_meta["license"].get("spdx_id") or api_meta["license"].get("name")

        entry = {
            "repo_id": repo_id,
            "owner": owner,
            "name": name,
            "url": web_url,
            "local_path": str(dest),
            "clone_status": clone_status,
            "clone_error": clone_error,
            "default_branch": default_branch,
            "commit_sha": commit_sha,
            "fetched_at_utc": fetched_at,
            "archived": api_meta.get("archived"),
            "disabled": api_meta.get("disabled"),
            "api_license": lic,
            "api_description": api_meta.get("description"),
            "api_stars": api_meta.get("stargazers_count"),
            "api_pushed_at": api_meta.get("pushed_at"),
            "api_topics": api_meta.get("topics", []),
        }
        manifest.append(entry)

    out_path = ROOT / "inventory" / "fetch-manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    ok_count = sum(1 for m in manifest if m["clone_status"] == "OK")
    print(f"\nDone: {ok_count}/{len(manifest)} repositories cloned successfully.")


if __name__ == "__main__":
    main()
