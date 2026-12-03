import csv
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Code\fakebook\research-output")
SOURCES = ROOT / "sources"
INVENTORY_DIR = ROOT / "inventory"
CLASS_DIR = ROOT / "classification"
STATIC_DIR = ROOT / "static-analysis"
QA_DIR = STATIC_DIR / "quality-assessments"
CHECKPOINTS_DIR = ROOT / "checkpoints"

CATEGORIES = [
    "CODING",
    "ARCHITECTURE",
    "CODE_REVIEW",
    "TESTING",
    "DATABASE",
    "FRONTEND",
    "CONTEXT_OPTIMIZATION",
]

# Strong out-of-scope domain signals (smart contracts, office docs, media, SaaS/PM, infra-only, HR/biz)
HARD_OOS_PATTERNS = [
    r"\b(solidity|cairo|starknet|move\s+lang|solana|anchor\s+program|algorand|ton\s+blockchain|smart\s+contract|building-secure-contracts|evm|defi|erc-?20|erc-?721|vyper|foundry|slither|medusa|echidna|halmos|certora|cosmwasm|substrate|hardhat|web3|blockchain|nft|tokenomics|zk-?snark|circom|noir\s+circuit)\b",
    r"\b(pdf|docx|pptx|xlsx|spreadsheet|powerpoint|word\s+document|excel|slack\s+gif|algorithmic\s+art|canvas\s+design|brand\s+guidelines|theme\s+factory|internal\s+comms|imagegen|image\s+generation|sora|video\s+generation|speech\s+synthesis|text-to-speech|transcribe|audio)\b",
    r"\b(burp\s*suite|ghidra|ida\s+pro|binary\s+analysis|reverse\s+engineering|malware|exploit\s+dev|fuzzing\s+harnesses\s+for\s+c|pentest|penetration\s+test|red\s+team|vulnerability\s+disclosure|cve|sarif|semgrep\s+rule|codeql\s+query|yara|supply\s+chain\s+attack|constant-time|cryptograph|zeroize|seatbelt|sandbox\s+escape|threat[- ]model)\b",
    r"\b(culture\s+index|hiring|recruiting|interview\s+candidate|seo|marketing|copywriting|social\s+media|newsletter|podcast|youtube|tweet|linkedin|sales\s+pipeline|billing|stripe\s+checkout|paypal|shopify|wordpress|salesforce|hubspot|zendesk|jira\s+ticket|linear\s+issue|notion\s+page|figma|obsidian|apple\s+notes|calendar|email\s+triage)\b",
    r"\b(kubernetes|helm\s+chart|terraform|ansible|pulumi|cloudflare\s+deploy|vercel\s+deploy|netlify|render\s+deploy|aws\s+cdk|iam\s+policy|github\s+actions|ci/cd\s+pipeline|jenkins|gitlab\s+ci|prometheus|grafana|opentelemetry\s+collector|incident\s+response|on-call|sre|runbook|dns|ssl\s+cert|nginx\s+ingress)\b",
    r"\b(ios\s+app|swiftui|xcode|macos\s+app|android\s+app|kotlin\s+android|flutter|winui|unity|unreal|godot|blender|3d\s+model|embedded\s+firmware|arduino|fpga|verilog)\b",
    r"\b(skill-creator|create-skill|plugin-creator|mcp-builder|writing-skills|setup-matt-pocock|caveman-setup|caveman-help|ponytail-help|academy-guide|using-superpowers|diagnosing-superpowers|caveman-stats|caveman-commit|git-commit|changelog|release-notes|open-source-release)\b",
]

# Weighted keyword patterns per category: (pattern, name_weight, desc_weight, body_weight)
CAT_RULES = {
    "CODING": [
        (r"\b(implement(?:ing|ation)?|feature\s+impl|code\s+gen(?:eration)?|coding|refactor(?:ing)?|bug\s*fix|debug(?:ging)?|diagnos(?:ing|e)\s+bug|systematic\s+debug|surgical\s+patch|lean\s+build|safe\s+refactor|incremental\s+implement)\b", 5.0, 3.0, 1.0),
        (r"\b(clean\s+code|maintainab|code\s+quality|best\s+practices|idiomatic|anti-?pattern|modern\s+python|typescript|javascript|java\s+21|spring\s+boot|golang|go\s+pro|rust\s+pro|python\s+pro|c\+\+|async\s+python|error\s+handling|resilience|concurrency|virtual\s+thread|webflux|reactive)\b", 3.5, 2.0, 0.8),
        (r"\b(prototype|worktree|executing\s+plans|finishing\s+a\s+development|subagent-driven|dispatching-parallel|verify-and-stop|verification-before-completion|investigate-first)\b", 3.5, 2.0, 0.5),
    ],
    "ARCHITECTURE": [
        (r"\b(architect(?:ure|ural)?|system\s+design|microservices?|modular\s+monolith|clean\s+architecture|hexagonal|domain[- ]driven|ddd|bounded\s+context|cqrs|event\s+sourcing|event[- ]driven|saga\s+pattern|outbox\s+pattern|design\s+pattern)\b", 6.0, 3.5, 1.2),
        (r"\b(api\s+design|rest\s+api|graphql|grpc|openapi|contract\s+design|interface\s+design|module\s+boundar|deep\s+module|codebase\s+design|domain\s+model|adr\b|architecture\s+decision|rfc\b|spec[- ]driven|technical\s+spec|software\s+design|scalab|distributed\s+system|idempoten|message\s+broker|kafka|rabbitmq)\b", 4.5, 2.5, 0.9),
        (r"\b(brainstorm(?:ing)?|writing[- ]plans|planning[- ]and[- ]task|to-spec|improve-codebase-architecture|codebase-architecture|service\s+boundar|dependency\s+inversion)\b", 3.5, 2.0, 0.5),
    ],
    "CODE_REVIEW": [
        (r"\b(code[- ]review|pr[- ]review|pull[- ]request[- ]review|differential[- ]review|evidence[- ]review|caveman[- ]review|ponytail[- ]review|requesting[- ]code[- ]review|receiving[- ]code[- ]review|reviewing[- ]code)\b", 7.0, 4.0, 1.5),
        (r"\b(code\s+smell|logic\s+error|bug\s+detection|regression\s+identif|false\s+positive|severity\s+classif|static\s+analysis|lint|review\s+checklist|diff\s+review|audit\s+diff|sharp\s+edges|property\s+review|fp-check)\b", 4.5, 2.5, 0.9),
        (r"\b(review(?:er|ing)?|pr\s+feedback|maintainability\s+review|code\s+audit|quality\s+gate)\b", 3.0, 2.0, 0.6),
    ],
    "TESTING": [
        (r"\b(test[- ]driven|tdd\b|unit\s+test|integration\s+test|e2e\s+test|end[- ]to[- ]end\s+test|api\s+test|webapp[- ]test|testing[- ]pyramid|test\s+automation|test\s+coverage|mutation\s+test|property[- ]based\s+test|contract\s+test|snapshot\s+test)\b", 7.0, 4.0, 1.5),
        (r"\b(pytest|junit|mockito|testcontainers|playwright|cypress|vitest|jest|webmvctest|datajpatest|wiremock|mocking|stub|fixture|flaky\s+test|test\s+case|assertion|regression\s+test|qa\s+browser|load\s+test|benchmark\s+test)\b", 4.5, 2.5, 0.9),
        (r"\b(testing|test\s+suite|test\s+strategy|test\s+debug|red[- ]green[- ]refactor)\b", 4.0, 2.0, 0.6),
    ],
    "DATABASE": [
        (r"\b(database|postgres(?:ql)?|mysql|sqlite|sql\s+quer|query\s+optim|indexing|database\s+schema|schema\s+design|database[- ]migration|schema[- ]migration|flyway|liquibase|alembic|prisma\s+migrat|drizzle|typeorm|sqlalchemy|spring[- ]data[- ]jpa|hibernate|orm\b|supabase\s+postgres)\b", 7.0, 4.0, 1.5),
        (r"\b(transaction(?:al)?|acid\b|isolation\s+level|deadlock|n\+1\s+quer|explain\s+analyze|b-?tree|gin\s+index|composite\s+index|partitioning|sharding|connection\s+pool|hikari|rls\b|row[- ]level\s+security|data\s+integrity|foreign\s+key|normalization|denormalization|nosql|mongodb|redis\s+data)\b", 4.5, 2.5, 1.0),
        (r"\b(entity\s+mapping|repository\s+layer|persistence|sql\b)\b", 3.0, 1.8, 0.5),
    ],
    "FRONTEND": [
        (r"\b(react\b|next\.?js|nextjs|frontend|front[- ]end|ui\s+implement|ui\s+component|component\s+design|composition[- ]patterns|web[- ]design|responsive\s+design|tailwind|css\b|html\b|dom\b|browser\s+ui|web[- ]artifacts|shadcn|radix|vue\b|svelte|angular|remix|astro)\b", 7.0, 4.0, 1.5),
        (r"\b(state\s+management|redux|zustand|react\s+query|hydration|server\s+components|rsc\b|core\s+web\s+vitals|lighthouse|bundle\s+size|code\s+splitting|lazy\s+loading|wcag|accessibility|a11y|aria\b|design\s+system|layout|viewport|rendering\s+performance|re-?render|memoization)\b", 4.5, 2.5, 1.0),
        (r"\b(ui\b|ux\b|web\s+app|styling|visual\s+design|interface\s+design)\b", 2.5, 1.5, 0.4),
    ],
    "CONTEXT_OPTIMIZATION": [
        (r"\b(context[- ]engineering|context[- ]compression|context[- ]optimization|context[- ]degradation|context[- ]fundamentals|context[- ]window|context[- ]management|self[- ]managed[- ]context|compaction[- ]control|memory[- ]systems|memory[- ]management|long[- ]context|information\s+retention)\b", 8.0, 5.0, 2.0),
        (r"\b(caveman|ultracave|megacave|ponytail|token\s+saving|token\s+compression|token\s+budget|output\s+token|input\s+token|terse|ultra[- ]concise|prompt\s+compression|context\s+rot|lost[- ]in[- ]the[- ]middle|progressive\s+disclosure|kv[- ]cache|handoff|session\s+handoff|context\s+budget|token\s+efficiency|audit[- ]context[- ]building|filesystem[- ]context)\b", 6.5, 3.5, 1.5),
        (r"\b(context\s+retrieval|context\s+selection|context\s+priorit|multi[- ]agent\s+patterns|subagent\s+context|tool[- ]design|hosted[- ]agents|project[- ]development)\b", 3.5, 2.0, 0.6),
    ],
}

# Explicit high-confidence overrides for well-known canonical skills so there is zero ambiguity
EXPLICIT_OVERRIDES = {
    # Context optimization repos
    "caveman": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", ["CODING"]),
    "ultracave": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "megacave": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "caveman-compress": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "caveman-optimize": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "caveman-explore": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", ["CODING"]),
    "caveman-discover": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "caveman-review": ("IN_SCOPE", "CODE_REVIEW", ["CONTEXT_OPTIMIZATION"]),
    "caveman-evidence-review": ("IN_SCOPE", "CODE_REVIEW", ["CONTEXT_OPTIMIZATION"]),
    "ponytail": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "ponytail-audit": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", ["CODE_REVIEW"]),
    "ponytail-debt": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", ["CODING"]),
    "ponytail-gain": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "ponytail-review": ("IN_SCOPE", "CODE_REVIEW", ["CONTEXT_OPTIMIZATION"]),
    # Caveman engineering skills
    "investigate-first": ("IN_SCOPE", "CODING", ["CONTEXT_OPTIMIZATION"]),
    "lean-build": ("IN_SCOPE", "CODING", ["CONTEXT_OPTIMIZATION"]),
    "safe-refactor": ("IN_SCOPE", "CODING", []),
    "surgical-patch": ("IN_SCOPE", "CODING", ["CONTEXT_OPTIMIZATION"]),
    "migration": ("IN_SCOPE", "CODING", []),
    "legacy-migration": ("IN_SCOPE", "CODING", ["ARCHITECTURE"]),
    "spring-boot-migration": ("IN_SCOPE", "CODING", []),
    "spring-ai-rag": ("PARTIALLY_IN_SCOPE", "CODING", ["DATABASE"]),
    "verify-and-stop": ("IN_SCOPE", "TESTING", ["CODING", "CONTEXT_OPTIMIZATION"]),
    "vector-forge": ("OUT_OF_SCOPE", "NONE", []),
    "scan": ("PARTIALLY_IN_SCOPE", "ARCHITECTURE", ["CONTEXT_OPTIMIZATION"]),
    # Supabase
    "supabase-postgres-best-practices": ("IN_SCOPE", "DATABASE", []),
    # Vercel
    "vercel-react-best-practices": ("IN_SCOPE", "FRONTEND", []),
    "vercel-composition-patterns": ("IN_SCOPE", "FRONTEND", ["ARCHITECTURE"]),
    "web-design-guidelines": ("IN_SCOPE", "FRONTEND", ["CODE_REVIEW"]),
    "vercel-react-native-skills": ("PARTIALLY_IN_SCOPE", "FRONTEND", []),
    # Anthropic
    "frontend-design": ("IN_SCOPE", "FRONTEND", []),
    "web-artifacts-builder": ("IN_SCOPE", "FRONTEND", []),
    "webapp-testing": ("IN_SCOPE", "TESTING", ["FRONTEND"]),
    # Obra Superpowers
    "systematic-debugging": ("IN_SCOPE", "CODING", ["TESTING"]),
    "test-driven-development": ("IN_SCOPE", "TESTING", ["CODING"]),
    "requesting-code-review": ("IN_SCOPE", "CODE_REVIEW", []),
    "receiving-code-review": ("IN_SCOPE", "CODE_REVIEW", []),
    "verification-before-completion": ("IN_SCOPE", "TESTING", ["CODING"]),
    "brainstorming": ("IN_SCOPE", "ARCHITECTURE", []),
    "writing-plans": ("IN_SCOPE", "ARCHITECTURE", ["CODING"]),
    "executing-plans": ("IN_SCOPE", "CODING", []),
    "subagent-driven-development": ("IN_SCOPE", "CODING", ["CONTEXT_OPTIMIZATION"]),
    "dispatching-parallel-agents": ("PARTIALLY_IN_SCOPE", "CODING", ["CONTEXT_OPTIMIZATION"]),
    "using-git-worktrees": ("PARTIALLY_IN_SCOPE", "CODING", []),
    "finishing-a-development-branch": ("PARTIALLY_IN_SCOPE", "CODING", []),
    # Addy Osmani
    "code-review-and-quality": ("IN_SCOPE", "CODE_REVIEW", []),
    "code-simplification": ("IN_SCOPE", "CODING", ["CODE_REVIEW"]),
    "debugging-and-error-recovery": ("IN_SCOPE", "CODING", []),
    "api-and-interface-design": ("IN_SCOPE", "ARCHITECTURE", []),
    "spec-driven-development": ("IN_SCOPE", "ARCHITECTURE", []),
    "planning-and-task-breakdown": ("IN_SCOPE", "ARCHITECTURE", []),
    "incremental-implementation": ("IN_SCOPE", "CODING", []),
    "performance-optimization": ("IN_SCOPE", "CODING", ["FRONTEND", "DATABASE"]),
    "frontend-ui-engineering": ("IN_SCOPE", "FRONTEND", []),
    "context-engineering": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "browser-testing-with-devtools": ("IN_SCOPE", "TESTING", ["FRONTEND"]),
    "idea-refine": ("PARTIALLY_IN_SCOPE", "ARCHITECTURE", []),
    # Matt Pocock
    "code-review": ("IN_SCOPE", "CODE_REVIEW", []),
    "codebase-design": ("IN_SCOPE", "ARCHITECTURE", []),
    "improve-codebase-architecture": ("IN_SCOPE", "ARCHITECTURE", ["CODING"]),
    "domain-modeling": ("IN_SCOPE", "ARCHITECTURE", ["DATABASE"]),
    "diagnosing-bugs": ("IN_SCOPE", "CODING", []),
    "tdd": ("IN_SCOPE", "TESTING", ["CODING"]),
    "implement": ("IN_SCOPE", "CODING", []),
    "implement-spec": ("IN_SCOPE", "CODING", ["ARCHITECTURE"]),
    "prototype": ("IN_SCOPE", "CODING", []),
    "handoff": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "claude-handoff": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    # Context engineering repo core skills
    "context-fundamentals": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "context-degradation": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "context-compression": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "context-optimization": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "memory-systems": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", ["ARCHITECTURE"]),
    "filesystem-context": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "compaction-control-profiling": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "self-managed-context": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", []),
    "multi-agent-patterns": ("IN_SCOPE", "CONTEXT_OPTIMIZATION", ["ARCHITECTURE"]),
    "tool-design": ("PARTIALLY_IN_SCOPE", "CONTEXT_OPTIMIZATION", ["ARCHITECTURE"]),
    "evaluation": ("PARTIALLY_IN_SCOPE", "TESTING", ["CONTEXT_OPTIMIZATION"]),
    "advanced-evaluation": ("PARTIALLY_IN_SCOPE", "TESTING", ["CONTEXT_OPTIMIZATION"]),
}

# Functional Equivalence Cluster Rules
FUNCTIONAL_CLUSTERS = [
    ("CLUSTER_TDD", "Test-Driven Development", r"\b(tdd|test[- ]driven)\b"),
    ("CLUSTER_CODE_REVIEW", "General / PR Code Review", r"\b(code[- ]review|pr[- ]review|caveman[- ]review|ponytail[- ]review|evidence[- ]review|differential[- ]review|requesting[- ]code[- ]review|receiving[- ]code[- ]review)\b"),
    ("CLUSTER_DEBUGGING", "Systematic Debugging & Bug Diagnosis", r"\b(debug|diagnos(?:ing|e)[- ]bug|error[- ]recovery|investigate[- ]first)\b"),
    ("CLUSTER_REFACTORING", "Refactoring & Code Simplification", r"\b(refactor|simplif|surgical[- ]patch|code[- ]improver)\b"),
    ("CLUSTER_VERIFICATION", "Pre-Completion Verification", r"\b(verification[- ]before[- ]completion|verify[- ]and[- ]stop)\b"),
    ("CLUSTER_CONTEXT_COMPRESSION", "Context & Token Compression", r"\b(context[- ]compression|caveman|ultracave|megacave|ponytail|compaction)\b"),
    ("CLUSTER_CONTEXT_ARCHITECTURE", "Context Engineering & Window Optimization", r"\b(context[- ]engineering|context[- ]optimization|context[- ]fundamentals|context[- ]degradation|self[- ]managed[- ]context|filesystem[- ]context|memory[- ]systems)\b"),
    ("CLUSTER_HANDOFF", "Session Handoff & Continuity", r"\b(handoff)\b"),
    ("CLUSTER_REACT_FRONTEND", "React / Next.js Best Practices & Composition", r"\b(react[- ]best[- ]practices|composition[- ]patterns|frontend[- ]design|frontend[- ]ui|nextjs|react[- ]state)\b"),
    ("CLUSTER_POSTGRES_SQL", "PostgreSQL / SQL Optimization & Schema Design", r"\b(postgres|sql[- ]optim|database[- ]schema|database[- ]migration|database[- ]design|query[- ]optim)\b"),
    ("CLUSTER_SPRING_JPA", "Spring Data JPA & Persistence", r"\b(spring[- ]data[- ]jpa|jpa|hibernate|database[- ]migrations)\b"),
    ("CLUSTER_SPRING_TESTING", "Spring Boot Testing & Testing Pyramid", r"\b(testing[- ]pyramid|spring[- ]boot[- ]testing|spring[- ]testing|integration[- ]test)\b"),
    ("CLUSTER_API_DESIGN", "API & Interface Design", r"\b(api[- ]design|api[- ]and[- ]interface|api[- ]versioning|graphql|rest[- ]api)\b"),
    ("CLUSTER_ARCHITECTURE_DESIGN", "System / Codebase Architecture & DDD", r"\b(architecture|codebase[- ]design|domain[- ]model|ddd|microservices|modular[- ]monolith)\b"),
    ("CLUSTER_SPEC_PLANNING", "Spec-Driven Development & Task Planning", r"\b(spec[- ]driven|to[- ]spec|writing[- ]plans|planning[- ]and[- ]task|brainstorming|implement[- ]spec)\b"),
    ("CLUSTER_BROWSER_E2E", "Browser / E2E / Webapp Testing", r"\b(webapp[- ]testing|browser[- ]testing|e2e[- ]testing|playwright|browser[- ]regression)\b"),
]


def read_skill_body(skill: dict) -> tuple[str, str]:
    p = SOURCES / skill["repo_id"] / skill["original_file_path"]
    raw = p.read_text(encoding="utf-8", errors="replace")
    if raw.startswith("\ufeff"):
        raw = raw[1:]
    lines = raw.splitlines()
    body = raw
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                body = "\n".join(lines[i + 1 :])
                break
    return raw, body


def classify_skill(skill: dict, body: str) -> dict:
    if skill["is_template"]:
        return {
            "classification_status": "OUT_OF_SCOPE",
            "scope_note": "TEMPLATE",
            "primary_category": "NONE",
            "secondary_categories": [],
            "category_scores": {},
            "classification_reason": "Template SKILL.md, not an executable skill",
        }
    if skill["intra_repo_mirror_of"]:
        return {
            "classification_status": "MIRROR_EXCLUDED",
            "scope_note": f"INTRA_REPO_MIRROR_OF:{skill['intra_repo_mirror_of']}",
            "primary_category": "MIRROR",
            "secondary_categories": [],
            "category_scores": {},
            "classification_reason": f"Mirror of {skill['intra_repo_mirror_of']}",
        }
    if skill["is_root_overview"]:
        return {
            "classification_status": "OUT_OF_SCOPE",
            "scope_note": "COLLECTION_ROOT_OVERVIEW",
            "primary_category": "NONE",
            "secondary_categories": [],
            "category_scores": {},
            "classification_reason": "Repository-level collection overview SKILL.md",
        }
    if "/tests/fixtures/" in skill["original_file_path"].lower() or "tests/fixtures/" in skill["original_file_path"].lower():
        return {
            "classification_status": "OUT_OF_SCOPE",
            "scope_note": "TEST_FIXTURE",
            "primary_category": "NONE",
            "secondary_categories": [],
            "category_scores": {},
            "classification_reason": "Test fixture SKILL.md inside plugin test suite, not a production skill",
        }

    sname = skill["skill_name"].lower().strip()
    path_l = skill["original_file_path"].lower()
    desc_l = skill["description"].lower()
    body_head = body[:3000].lower()

    # Check explicit overrides first
    if sname in EXPLICIT_OVERRIDES:
        status, prim, secs = EXPLICIT_OVERRIDES[sname]
        return {
            "classification_status": status,
            "scope_note": "EXPLICIT_VERIFIED",
            "primary_category": prim,
            "secondary_categories": secs,
            "category_scores": {prim: 10.0},
            "classification_reason": f"Explicitly verified canonical mapping for '{sname}'",
        }

    # Check hard out-of-scope patterns on name + path + description
    name_desc = f"{sname} {path_l} {desc_l}"
    oos_hits = []
    for pat in HARD_OOS_PATTERNS:
        m = re.search(pat, name_desc, re.IGNORECASE)
        if m:
            oos_hits.append(m.group(0))

    # Score all 7 categories
    scores = {}
    for cat, rules in CAT_RULES.items():
        sc = 0.0
        for pat, nw, dw, bw in rules:
            if re.search(pat, sname + " " + path_l, re.IGNORECASE):
                sc += nw
            if re.search(pat, desc_l, re.IGNORECASE):
                sc += dw
            body_matches = len(re.findall(pat, body_head, re.IGNORECASE))
            if body_matches:
                sc += min(3, body_matches) * bw
        scores[cat] = round(sc, 2)

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_cat, top_score = ranked[0]
    secondaries = [c for c, s in ranked[1:] if s >= max(3.0, top_score * 0.45)]

    # Decide scope status
    if oos_hits:
        # Check if it's genuinely PARTIALLY_IN_SCOPE (e.g., high coding/review/testing/db score despite infra/security mention)
        # Never promote blockchain/office/media/HR/meta-skill to IN_SCOPE
        is_hard_non_swe = any(
            re.search(p, name_desc, re.IGNORECASE)
            for p in HARD_OOS_PATTERNS[:4] + [HARD_OOS_PATTERNS[5], HARD_OOS_PATTERNS[6]]
        )
        if is_hard_non_swe:
            return {
                "classification_status": "OUT_OF_SCOPE",
                "scope_note": f"OOS_DOMAIN:{','.join(oos_hits[:3])}",
                "primary_category": "NONE",
                "secondary_categories": [],
                "category_scores": scores,
                "classification_reason": f"Excluded non-target domain signal: {oos_hits[:3]}",
            }
        # Infra/DevOps or security overlap
        if top_score >= 6.0:
            return {
                "classification_status": "PARTIALLY_IN_SCOPE",
                "scope_note": f"PARTIAL_WITH:{','.join(oos_hits[:2])}",
                "primary_category": top_cat,
                "secondary_categories": secondaries[:2],
                "category_scores": scores,
                "classification_reason": f"Partial overlap with {top_cat} (score={top_score}) alongside out-of-scope domain {oos_hits[:2]}",
            }
        return {
            "classification_status": "OUT_OF_SCOPE",
            "scope_note": f"OOS_INFRA:{','.join(oos_hits[:2])}",
            "primary_category": "NONE",
            "secondary_categories": [],
            "category_scores": scores,
            "classification_reason": f"Infrastructure/Ops skill outside 7 core SWE categories ({oos_hits[:2]})",
        }

    # Spring Boot repos are almost all SWE coding/architecture/testing/database unless ops/observability/security
    if top_score >= 5.0:
        return {
            "classification_status": "IN_SCOPE",
            "scope_note": "RULE_HIGH_CONFIDENCE",
            "primary_category": top_cat,
            "secondary_categories": secondaries[:3],
            "category_scores": scores,
            "classification_reason": f"Strong match to {top_cat} (score={top_score})",
        }
    if top_score >= 2.5:
        return {
            "classification_status": "PARTIALLY_IN_SCOPE",
            "scope_note": "RULE_MODERATE",
            "primary_category": top_cat,
            "secondary_categories": secondaries[:2],
            "category_scores": scores,
            "classification_reason": f"Moderate match to {top_cat} (score={top_score})",
        }
    return {
        "classification_status": "OUT_OF_SCOPE",
        "scope_note": "UNMATCHED_LOW_SIGNAL",
        "primary_category": "NONE",
        "secondary_categories": [],
        "category_scores": scores,
        "classification_reason": f"No strong match to the 7 target categories (max={top_cat}:{top_score})",
    }


def evaluate_static_quality(skill: dict, raw: str, body: str) -> dict:
    """Level 1 Static Quality Evaluation (0-100) across the 8 required criteria."""
    lines = body.splitlines()
    headings = [l for l in lines if re.match(r"^#{1,4}\s+", l)]
    code_blocks = len(re.findall(r"```", body)) // 2
    numbered_steps = len(re.findall(r"^\s*\d+\.\s+", body, re.MULTILINE))
    bullet_items = len(re.findall(r"^\s*[-*]\s+", body, re.MULTILINE))
    checkboxes = len(re.findall(r"^\s*[-*]\s+\[[ xX]\]", body, re.MULTILINE))
    low = body.lower()
    desc = skill["description"]
    desc_l = desc.lower()

    # 1. Instruction Clarity (15 pts)
    c_clarity = 0.0
    if len(headings) >= 3:
        c_clarity += 4.0
    elif len(headings) >= 1:
        c_clarity += 2.0
    if code_blocks >= 2:
        c_clarity += 4.0
    elif code_blocks == 1:
        c_clarity += 2.5
    if re.search(r"\b(do not|don't|never|avoid|anti-?pattern|bad|good|instead of|wrong|correct)\b", low):
        c_clarity += 3.5
    if (numbered_steps + bullet_items) >= 8:
        c_clarity += 3.5
    elif (numbered_steps + bullet_items) >= 3:
        c_clarity += 2.0

    # 2. Task Coverage (15 pts)
    c_coverage = 0.0
    if re.search(r"\b(when to use|scope|objective|goal|purpose|overview|capabilities)\b", low):
        c_coverage += 4.0
    if re.search(r"\b(edge case|error|fail|fallback|exception|pitfall|gotcha|troubleshoot)\b", low):
        c_coverage += 4.0
    if re.search(r"\b(when not to|out of scope|non-?goal|do not use|skip|limit|boundary|constraint)\b", low):
        c_coverage += 4.0
    if re.search(r"\b(input|output|deliverable|artifact|format|result|report)\b", low):
        c_coverage += 3.0

    # 3. Trigger Definition (15 pts)
    c_trigger = 0.0
    if desc:
        if 60 <= len(desc) <= 1024:
            c_trigger += 5.0
        elif 20 <= len(desc) < 60:
            c_trigger += 2.5
        elif len(desc) > 1024:
            c_trigger += 2.0
        if re.search(r"\b(use when|triggers? on|invoke when|activate when|when the user|when asked|apply when|for tasks|whenever)\b", desc_l):
            c_trigger += 6.0
        elif re.search(r"\b(when|use for|helps|guides|supports)\b", desc_l):
            c_trigger += 3.0
        if re.search(r"\b(do not use|not for|skip when|instead of|rather than|only when)\b", desc_l):
            c_trigger += 4.0
        elif len(desc) >= 120:
            c_trigger += 2.0

    # 4. Workflow Quality (15 pts)
    c_workflow = 0.0
    if re.search(r"\b(phase\s*\d|step\s*\d|workflow|process|procedure|pipeline|stage\s*\d)\b", low):
        c_workflow += 5.0
    elif numbered_steps >= 3:
        c_workflow += 3.5
    if numbered_steps >= 4:
        c_workflow += 4.0
    elif numbered_steps >= 2:
        c_workflow += 2.0
    if re.search(r"\b(if\b.*\bthen\b|decision|choose|branch|criteria|priorit|before\s+proceeding|gate)\b", low):
        c_workflow += 3.5
    if re.search(r"##\s*(output|template|format|report|deliverable|checklist)", low) or checkboxes >= 2:
        c_workflow += 2.5

    # 5. Verification (15 pts)
    c_verif = 0.0
    if re.search(r"\b(verif(?:y|ication)|validat(?:e|ion)|confirm|check\s+that|ensure\s+that)\b", low):
        c_verif += 4.5
    if re.search(r"\b(run\s+test|pytest|mvn\s+test|npm\s+test|pnpm\s+test|vitest|jest|junit|playwright|lint|typecheck|build\s+pass|exit\s+code)\b", low):
        c_verif += 4.5
    if re.search(r"\b(acceptance\s+criteria|checklist|evidence|proof|assert|must\s+pass|regression)\b", low):
        c_verif += 3.5
    if checkboxes >= 3 or re.search(r"##\s*(verification|checklist|quality|validation|done)", low):
        c_verif += 2.5

    # 6. Dependencies (10 pts)
    c_deps = 0.0
    has_compat_or_tools = bool(skill["required_tools"]) or any(d.startswith("compatibility:") for d in skill["dependencies"])
    has_prereq_section = bool(re.search(r"\b(prerequisit|requirement|dependenc|require[sd]?|install|environment|compatibility)\b", low))
    if has_compat_or_tools:
        c_deps += 5.0
    elif not skill["dependencies"] and skill["scripts_count"] == 0:
        # Pure instruction skill with zero external tool dependency
        c_deps += 6.0
    else:
        c_deps += 2.5
    if has_prereq_section:
        c_deps += 5.0
    elif not skill["dependencies"] and skill["scripts_count"] == 0:
        c_deps += 2.5
    else:
        c_deps += 1.5
    c_deps = min(10.0, c_deps)

    # 7. Compatibility (8 pts)
    c_compat = 0.0
    if skill["validation_status"] == "VALID":
        c_compat += 5.0
    elif skill["validation_status"] == "VALID_WITH_WARNINGS":
        c_compat += 3.5
    else:
        c_compat += 1.0
    # Check runtime lock-in
    lock_in = bool(re.search(r"\b(claude\s+code\s+only|cursor\s+only|mcp__[a-z]+)\b", low))
    if not lock_in and len(skill["supported_runtime"]) >= 1:
        c_compat += 3.0
    else:
        c_compat += 1.5

    # 8. Maintainability (7 pts)
    c_maint = 0.0
    lc = skill["line_count"]
    # Progressive disclosure sweet spot (agentskills.io recommends <= 500 lines in SKILL.md, offloading details to references/)
    if 30 <= lc <= 450:
        c_maint += 3.0
    elif lc > 450 and skill["references_count"] > 0:
        c_maint += 2.0
    elif lc > 450:
        c_maint += 1.0
    else:
        # Very short (<30 lines): easy to maintain, slight deduction if sparse
        c_maint += 2.0
    if skill["references_count"] > 0 or skill["scripts_count"] > 0:
        c_maint += 1.5
    elif lc <= 250:
        c_maint += 1.5
    # Broken refs check
    has_broken = any("Unresolved relative file refs" in w for w in skill["validation_warnings"])
    if not has_broken:
        c_maint += 1.5
    if skill["license"] and skill["license"] != "NOT_SPECIFIED":
        c_maint += 1.0

    total = round(
        c_clarity + c_coverage + c_trigger + c_workflow + c_verif + c_deps + c_compat + c_maint,
        1,
    )
    return {
        "static_quality_score": min(100.0, total),
        "breakdown": {
            "instruction_clarity_15": round(c_clarity, 1),
            "task_coverage_15": round(c_coverage, 1),
            "trigger_definition_15": round(c_trigger, 1),
            "workflow_quality_15": round(c_workflow, 1),
            "verification_15": round(c_verif, 1),
            "dependencies_10": round(c_deps, 1),
            "compatibility_8": round(c_compat, 1),
            "maintainability_7": round(c_maint, 1),
        },
        "metrics": {
            "headings": len(headings),
            "code_blocks": code_blocks,
            "numbered_steps": numbered_steps,
            "bullet_items": bullet_items,
            "checkboxes": checkboxes,
            "line_count": lc,
            "approx_tokens": skill["approx_tokens"],
        },
    }


def make_shingles(text: str, k: int = 3) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < k:
        return set()
    return {tuple(words[i : i + k]) for i in range(len(words) - k + 1)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def main():
    CLASS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    skills = json.loads((INVENTORY_DIR / "skills.json").read_text(encoding="utf-8"))
    bodies = {}
    shingles = {}
    enriched = []

    for s in skills:
        raw, body = read_skill_body(s)
        bodies[s["skill_id"]] = body
        shingles[s["skill_id"]] = make_shingles(body, 3)
        cls = classify_skill(s, body)
        sq = evaluate_static_quality(s, raw, body)
        rec = dict(s)
        rec.update(cls)
        rec["static_quality_score"] = sq["static_quality_score"]
        rec["static_breakdown"] = sq["breakdown"]
        rec["static_metrics"] = sq["metrics"]
        rec["duplicate_group"] = ""
        rec["functional_cluster"] = ""
        enriched.append(rec)

    # Assign functional clusters for IN_SCOPE and PARTIALLY_IN_SCOPE skills
    for r in enriched:
        if r["classification_status"] in ("IN_SCOPE", "PARTIALLY_IN_SCOPE"):
            target = f"{r['skill_name']} {r['original_file_path']} {r['description'][:250]}"
            for cid, clabel, pat in FUNCTIONAL_CLUSTERS:
                if re.search(pat, target, re.IGNORECASE):
                    r["functional_cluster"] = cid
                    break

    # Duplicate & Overlap Detection
    duplicates_rows = []
    dup_group_id = 0
    by_id = {r["skill_id"]: r for r in enriched}

    # 1. Exact content / body hash matches (including intra-repo mirrors and cross-repo exact copies)
    by_body_hash = defaultdict(list)
    for r in enriched:
        if not r["is_template"]:
            by_body_hash[r["body_sha256"]].append(r)

    for bh, group in by_body_hash.items():
        if len(group) > 1:
            dup_group_id += 1
            gid = f"DUP-EXACT-{dup_group_id:03d}"
            repos = {g["repo_id"] for g in group}
            rel_type = "CROSS_REPO_IDENTICAL_BODY" if len(repos) > 1 else "INTRA_REPO_MIRROR"
            for g in group:
                g["duplicate_group"] = gid
            canonical = group[0]
            for other in group[1:]:
                duplicates_rows.append({
                    "group_id": gid,
                    "relation_type": rel_type,
                    "skill_a": canonical["skill_id"],
                    "repo_a": canonical["repo_id"],
                    "name_a": canonical["skill_name"],
                    "skill_b": other["skill_id"],
                    "repo_b": other["repo_id"],
                    "name_b": other["skill_name"],
                    "instruction_jaccard": 1.0,
                    "same_name": canonical["skill_name"].lower() == other["skill_name"].lower(),
                    "notes": f"Exact content match={canonical['content_sha256'] == other['content_sha256']}",
                })

    # 2. Cross-repo same-name comparisons (do NOT assume identical — measure Jaccard!)
    active = [r for r in enriched if not r["is_template"] and not r["intra_repo_mirror_of"] and not r["is_root_overview"]]
    by_norm_name = defaultdict(list)
    for r in active:
        norm = re.sub(r"^(vercel|supabase|spring-boot|spring)-", "", r["skill_name"].lower().strip())
        by_norm_name[norm].append(r)

    seen_pairs = set()
    for norm, group in sorted(by_norm_name.items()):
        if len(group) > 1:
            repos = {g["repo_id"] for g in group}
            if len(repos) < 2:
                continue
            dup_group_id += 1
            gid = f"DUP-NAME-{dup_group_id:03d}"
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    a, b = group[i], group[j]
                    if a["repo_id"] == b["repo_id"]:
                        continue
                    pair = tuple(sorted([a["skill_id"], b["skill_id"]]))
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    jac = round(jaccard(shingles[a["skill_id"]], shingles[b["skill_id"]]), 4)
                    same_cat = a["primary_category"] == b["primary_category"] and a["primary_category"] != "NONE"
                    if jac >= 0.45:
                        rtype = "TRUE_INSTRUCTION_DUPLICATE"
                    elif same_cat:
                        rtype = "FUNCTIONAL_EQUIVALENT_DIFFERENT_IMPL"
                    else:
                        rtype = "NAME_COLLISION_DISTINCT_PURPOSE"
                    if not a["duplicate_group"]:
                        a["duplicate_group"] = gid
                    if not b["duplicate_group"]:
                        b["duplicate_group"] = gid
                    duplicates_rows.append({
                        "group_id": gid,
                        "relation_type": rtype,
                        "skill_a": a["skill_id"],
                        "repo_a": a["repo_id"],
                        "name_a": a["skill_name"],
                        "skill_b": b["skill_id"],
                        "repo_b": b["repo_id"],
                        "name_b": b["skill_name"],
                        "instruction_jaccard": jac,
                        "same_name": True,
                        "notes": f"cat_a={a['primary_category']}, cat_b={b['primary_category']}",
                    })

    # 3. High instruction overlap across IN_SCOPE skills (even with different names!)
    in_scope_active = [r for r in active if r["classification_status"] in ("IN_SCOPE", "PARTIALLY_IN_SCOPE")]
    for i in range(len(in_scope_active)):
        a = in_scope_active[i]
        sa = shingles[a["skill_id"]]
        if len(sa) < 30:
            continue
        for j in range(i + 1, len(in_scope_active)):
            b = in_scope_active[j]
            if a["repo_id"] == b["repo_id"]:
                continue
            pair = tuple(sorted([a["skill_id"], b["skill_id"]]))
            if pair in seen_pairs:
                continue
            sb = shingles[b["skill_id"]]
            if len(sb) < 30:
                continue
            jac = jaccard(sa, sb)
            if jac >= 0.25:
                seen_pairs.add(pair)
                dup_group_id += 1
                gid = f"DUP-OVLP-{dup_group_id:03d}"
                duplicates_rows.append({
                    "group_id": gid,
                    "relation_type": "HIGH_INSTRUCTION_OVERLAP",
                    "skill_a": a["skill_id"],
                    "repo_a": a["repo_id"],
                    "name_a": a["skill_name"],
                    "skill_b": b["skill_id"],
                    "repo_b": b["repo_id"],
                    "name_b": b["skill_name"],
                    "instruction_jaccard": round(jac, 4),
                    "same_name": a["skill_name"].lower() == b["skill_name"].lower(),
                    "notes": f"cat_a={a['primary_category']}, cat_b={b['primary_category']}",
                })

    # 4. Intra-repo version variants (e.g., rrezartprebreza spring-boot-3 vs spring-boot-4)
    by_repo_name = defaultdict(list)
    for r in active:
        by_repo_name[(r["repo_id"], r["skill_name"].lower())].append(r)
    for (rid, sname), grp in sorted(by_repo_name.items()):
        if len(grp) > 1:
            for i in range(len(grp)):
                for j in range(i + 1, len(grp)):
                    a, b = grp[i], grp[j]
                    pair = tuple(sorted([a["skill_id"], b["skill_id"]]))
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    jac = round(jaccard(shingles[a["skill_id"]], shingles[b["skill_id"]]), 4)
                    dup_group_id += 1
                    gid = f"DUP-VER-{dup_group_id:03d}"
                    duplicates_rows.append({
                        "group_id": gid,
                        "relation_type": "INTRA_REPO_VERSION_VARIANT",
                        "skill_a": a["skill_id"],
                        "repo_a": a["repo_id"],
                        "name_a": a["skill_name"],
                        "skill_b": b["skill_id"],
                        "repo_b": b["repo_id"],
                        "name_b": b["skill_name"],
                        "instruction_jaccard": jac,
                        "same_name": True,
                        "notes": f"path_a={a['original_file_path']}, path_b={b['original_file_path']}",
                    })

    # Save enriched skills.json
    (INVENTORY_DIR / "skills.json").write_text(
        json.dumps(enriched, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Save duplicates.csv
    dup_fields = [
        "group_id", "relation_type", "skill_a", "repo_a", "name_a",
        "skill_b", "repo_b", "name_b", "instruction_jaccard", "same_name", "notes",
    ]
    with (INVENTORY_DIR / "duplicates.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=dup_fields)
        w.writeheader()
        w.writerows(duplicates_rows)

    # Save classification CSVs
    cls_fields = [
        "skill_id", "skill_name", "repo_id", "original_file_path",
        "classification_status", "primary_category", "secondary_categories",
        "functional_cluster", "static_quality_score", "validation_status",
        "approx_tokens", "duplicate_group", "classification_reason",
    ]
    def write_cls_csv(path: Path, rows: list[dict]):
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cls_fields)
            w.writeheader()
            for r in rows:
                row = {k: r.get(k, "") for k in cls_fields}
                row["secondary_categories"] = "; ".join(r.get("secondary_categories", []))
                w.writerow(row)

    write_cls_csv(CLASS_DIR / "category-mapping.csv", enriched)
    write_cls_csv(CLASS_DIR / "in-scope.csv", [r for r in enriched if r["classification_status"] == "IN_SCOPE"])
    write_cls_csv(CLASS_DIR / "partially-in-scope.csv", [r for r in enriched if r["classification_status"] == "PARTIALLY_IN_SCOPE"])
    write_cls_csv(CLASS_DIR / "out-of-scope.csv", [r for r in enriched if r["classification_status"] == "OUT_OF_SCOPE"])

    # Save static quality assessments per repo
    by_repo = defaultdict(list)
    for r in enriched:
        by_repo[r["repo_id"]].append({
            "skill_id": r["skill_id"],
            "skill_name": r["skill_name"],
            "path": r["original_file_path"],
            "classification_status": r["classification_status"],
            "primary_category": r["primary_category"],
            "static_quality_score": r["static_quality_score"],
            "breakdown": r["static_breakdown"],
            "metrics": r["static_metrics"],
            "validation_status": r["validation_status"],
        })
    for repo_id, items in by_repo.items():
        (QA_DIR / f"{repo_id}.json").write_text(
            json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    # Compute summary stats
    status_counts = defaultdict(int)
    prim_counts_in = defaultdict(int)
    prim_counts_part = defaultdict(int)
    multi_cat_count = 0
    cluster_counts = defaultdict(int)
    unclassified_active = 0

    for r in enriched:
        status_counts[r["classification_status"]] += 1
        if r["classification_status"] == "IN_SCOPE":
            prim_counts_in[r["primary_category"]] += 1
            if r["secondary_categories"]:
                multi_cat_count += 1
        elif r["classification_status"] == "PARTIALLY_IN_SCOPE":
            prim_counts_part[r["primary_category"]] += 1
            if r["secondary_categories"]:
                multi_cat_count += 1
        elif r["classification_status"] == "OUT_OF_SCOPE" and r["scope_note"] == "UNMATCHED_LOW_SIGNAL":
            unclassified_active += 1
        if r["functional_cluster"]:
            cluster_counts[r["functional_cluster"]] += 1

    in_scope_scores = [r["static_quality_score"] for r in enriched if r["classification_status"] == "IN_SCOPE"]
    avg_static_in = round(sum(in_scope_scores) / len(in_scope_scores), 2) if in_scope_scores else 0.0

    cp = {
        "phase": "PHASE_2_CLASSIFICATION_AND_STATIC_ANALYSIS",
        "status": "COMPLETED",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_skill_records": len(enriched),
        "by_classification_status": dict(status_counts),
        "in_scope_by_primary_category": dict(prim_counts_in),
        "partially_in_scope_by_primary_category": dict(prim_counts_part),
        "multi_category_skills_count": multi_cat_count,
        "unmatched_low_signal_oos": unclassified_active,
        "duplicate_pairs_detected": len(duplicates_rows),
        "duplicate_by_relation_type": {
            k: sum(1 for d in duplicates_rows if d["relation_type"] == k)
            for k in sorted({d["relation_type"] for d in duplicates_rows})
        },
        "functional_clusters": dict(sorted(cluster_counts.items(), key=lambda x: -x[1])),
        "in_scope_mean_static_score": avg_static_in,
    }
    (CHECKPOINTS_DIR / "phase2_classification_static.json").write_text(
        json.dumps(cp, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("=== PHASE 2 CLASSIFICATION & STATIC ANALYSIS SUMMARY ===")
    print(json.dumps(cp, indent=2))

    print("\n=== TOP 5 STATIC-SCORED IN_SCOPE SKILLS PER CATEGORY ===")
    for cat in CATEGORIES:
        c_skills = sorted(
            [r for r in enriched if r["classification_status"] == "IN_SCOPE" and r["primary_category"] == cat],
            key=lambda x: (-x["static_quality_score"], x["approx_tokens"]),
        )
        print(f"\n[{cat}] (IN_SCOPE={len(c_skills)}, PARTIAL={prim_counts_part.get(cat,0)})")
        for r in c_skills[:7]:
            print(f"  {r['static_quality_score']:5.1f} | {r['approx_tokens']:5d} tok | {r['repo_id']:38s} | {r['skill_name']} (sec={r['secondary_categories']})")


if __name__ == "__main__":
    main()
