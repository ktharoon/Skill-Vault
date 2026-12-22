#!/usr/bin/env python3
"""
Phase 3: Agent Integration & Selection
Intent parsing, questionnaire flow, skill scoring, and dependency-resolved
chain selection for the Skill Vault orchestrator.

Usage:
    python phase3_selector.py --index "C:\\Users\\Tharoon\\Downloads\\skills-index.json" --links "C:\\Users\\Tharoon\\Downloads\\skills-links.json" --task "Build a premium animated landing page"
"""

import os
import re
import json
import sys
import argparse
from pathlib import Path
from collections import Counter, deque


# ---------------------------------------------------------------------------
# Questionnaire definition (default mode)
# ---------------------------------------------------------------------------

QUESTIONS = [
    {
        "id": "domain",
        "question": "What domain is this task in? (e.g., web UI, 3D, game dev, document, automation, illustration)",
        "type": "text",
        "help": "Helps narrow down skills by category.",
    },
    {
        "id": "output",
        "question": "What should the output be? (e.g., HTML, Three.js scene, PDF, spreadsheet, SVG, code, animation)",
        "type": "text",
        "help": "Matches skills by their output capabilities.",
    },
    {
        "id": "style",
        "question": "What style or aesthetic are you aiming for? (e.g., minimalist, brutalist, premium, retro, cosmic, flat, neon)",
        "type": "text",
        "help": "Matches skills by design aesthetic tags.",
    },
    {
        "id": "constraints",
        "question": "Any technical constraints? (e.g., mobile-first, 60fps, read-only, no external APIs, React, Python)",
        "type": "text",
        "help": "Filters out skills that require disallowed tools or environments.",
    },
    {
        "id": "depth",
        "question": "How much detail do you need? (e.g., just skill names, full setup instructions, ready-to-run code)",
        "type": "text",
        "help": "Determines how deeply the orchestrator should go.",
    },
]

# ---------------------------------------------------------------------------
# Intent parsing keywords
# ---------------------------------------------------------------------------

DOMAIN_KEYWORDS = {
    "3D & Materials": ["3d", "three", "webgl", "mesh", "material", "shader", "geometry", "gltf", "procedural"],
    "Animation": ["animate", "gsap", "lenis", "scroll", "motion", "transition", "timeline", "keyframe"],
    "Game Development": ["game", "unity", "godot", "unreal", "npc", "inventory", "physics", "tilemap", "combat"],
    "Web UI": ["website", "landing", "react", "vue", "ui", "interface", "frontend", "dashboard", "page"],
    "Browser Automation": ["browser", "playwright", "automation", "click", "snapshot", "webpage", "dom"],
    "PDF": ["pdf", "document", "report", "form", "fill"],
    "Spreadsheets": ["spreadsheet", "excel", "xlsx", "csv", "table", "data", "chart"],
    "Word Documents": ["docx", "word", "letter", "memo", "document"],
    "Presentations": ["pptx", "powerpoint", "slide", "deck", "presentation"],
    "Video": ["video", "recording", "ffmpeg", "animation", "film"],
    "Illustration": ["illustration", "drawing", "svg", "art", "sketch", "visual", "icon"],
    "QA / Audit": ["audit", "review", "test", "verify", "validation", "check"],
    "Higgsfield": ["higgsfield", "brandkit", "generate", "marketplace", "soul-id"],
}

STYLE_KEYWORDS = {
    "minimal": ["minimal", "minimalist", "clean", "simple", "whitespace"],
    "brutalist": ["brutalist", "raw", "anti-design", "concrete", "jarring"],
    "premium": ["premium", "luxury", "apple", "refined", "polished", "elegant"],
    "retro": ["retro", "vintage", "nostalgia", "old-school", "classic"],
    "cosmic": ["cosmic", "sci-fi", "futuristic", "neon", "space", "galaxy"],
    "flat": ["flat", "2d", "vector", "svg", "minimal"],
    "neon": ["neon", "glow", "electric", "vibrant"],
    "glassmorphism": ["glass", "frosted", "translucent", "blur"],
    "neumorphism": ["neumorphism", "extruded", "soft", "tactile"],
    "cyberpunk": ["cyberpunk", "matrix", "dark", "hacker", "terminal"],
}

OUTPUT_KEYWORDS = {
    "html": ["html", "website", "web page", "landing page"],
    "svg": ["svg", "illustration", "vector", "icon", "graphic"],
    "threejs": ["three.js", "3d scene", "3d", "webgl"],
    "pdf": ["pdf", "document", "report"],
    "xlsx": ["spreadsheet", "excel", "xlsx", "table"],
    "docx": ["docx", "word", "letter"],
    "pptx": ["pptx", "powerpoint", "slide", "deck"],
    "code": ["code", "script", "program", "function", "component"],
    "animation": ["animation", "motion", "gsap", "scroll"],
}


# ---------------------------------------------------------------------------
# Skill scoring
# ---------------------------------------------------------------------------

def score_skill(skill: dict, answers: dict, links_data: dict) -> float:
    """
    Score a skill (0.0 to 1.0) based on how well it matches the user's answers.
    Factors: category match, tag match, keyword match, connection strength.
    """
    score = 0.0
    max_score = 0.0

    # --- Category match (weight: 0.30) ---
    max_score += 0.30
    user_domain = answers.get("domain", "").lower()
    user_output = answers.get("output", "").lower()
    user_style = answers.get("style", "").lower()
    user_constraints = answers.get("constraints", "").lower()

    skill_category = skill.get("category", "").lower()
    skill_tags = [t.lower() for t in skill.get("tags", [])]
    skill_description = skill.get("description", "").lower()

    # Direct category keyword match
    for domain_cat, keywords in DOMAIN_KEYWORDS.items():
        for kw in keywords:
            if kw in user_domain or kw in user_output:
                if domain_cat.lower() == skill_category:
                    score += 0.30
                    break

    # --- Tag match (weight: 0.25) ---
    max_score += 0.25
    all_user_text = f"{user_domain} {user_output} {user_style} {user_constraints}"
    tag_matches = 0
    for tag in skill_tags:
        if tag in all_user_text:
            tag_matches += 1
    if skill_tags:
        score += 0.25 * (tag_matches / len(skill_tags))

    # --- Description keyword match (weight: 0.20) ---
    max_score += 0.20
    desc_matches = 0
    for kw_set in [DOMAIN_KEYWORDS, STYLE_KEYWORDS, OUTPUT_KEYWORDS]:
        for _cat, keywords in kw_set.items():
            for kw in keywords:
                if kw in all_user_text and kw in skill_description:
                    desc_matches += 1
    if desc_matches > 0:
        score += min(0.20, 0.05 * desc_matches)

    # --- Connection strength from links graph (weight: 0.15) ---
    max_score += 0.15
    # Count how many other high-scoring skills link to this one
    # This is computed later in chain selection, so base it on link count for now
    link_count = len(skill.get("related", []))
    if link_count > 0:
        score += min(0.15, 0.01 * link_count)

    # --- Constraints filter (weight: 0.10) ---
    max_score += 0.10
    allowed_tools = skill.get("allowed_tools", [])
    constraint_penalty = 0.0
    if user_constraints:
        if "no external apis" in user_constraints:
            # Skills that mention external APIs in description get penalized
            if "api" in skill_description or "external" in skill_description:
                constraint_penalty += 0.05
        if "read-only" in user_constraints:
            if allowed_tools and any("write" in t.lower() or "delete" in t.lower() for t in allowed_tools):
                constraint_penalty += 0.05
        if "python" in user_constraints:
            if "python" not in skill_description and "python" not in skill_tags:
                constraint_penalty += 0.03
        if "react" in user_constraints:
            if "react" not in skill_tags and "react" not in skill_description:
                constraint_penalty += 0.05

    score = max(0.0, score - constraint_penalty)

    # Normalize
    if max_score > 0:
        return score / max_score
    return 0.0


# ---------------------------------------------------------------------------
# Dependency resolution (topological sort)
# ---------------------------------------------------------------------------

def resolve_dependencies(selected_skill_ids: list, links_data: dict) -> list:
    """
    Given a list of selected skill IDs, resolve dependency order using the
    links graph. Skills with 'depends-on' relationships run first.
    Returns a topologically sorted list.
    """
    # Build adjacency: skill -> set of skills it depends on
    depends_on = {sid: set() for sid in selected_skill_ids}
    selected_set = set(selected_skill_ids)

    for link in links_data.get("links", []):
        source = link["from"]
        target = link["to"]
        rel_type = link["type"]

        if source in selected_set and target in selected_set:
            if rel_type == "depends-on":
                # source depends on target -> target runs first
                depends_on[source].add(target)

    # Topological sort (Kahn's algorithm)
    in_degree = {sid: 0 for sid in selected_skill_ids}
    for sid in selected_skill_ids:
        for dep in depends_on[sid]:
            if dep in in_degree:
                in_degree[dep] += 0  # ensure dep exists
    # Recompute: in_degree of a node = number of nodes that depend on it
    # Actually for Kahn: in_degree[node] = number of edges pointing TO node
    in_degree = {sid: 0 for sid in selected_skill_ids}
    adj = {sid: [] for sid in selected_skill_ids}  # adj[u] = nodes that u points to (u must come before)
    for sid in selected_skill_ids:
        for dep in depends_on[sid]:
            if dep in adj:
                adj[dep].append(sid)  # dep -> sid
                in_degree[sid] += 1

    queue = deque([sid for sid in selected_skill_ids if in_degree[sid] == 0])
    # Sort queue alphabetically for deterministic output
    queue = deque(sorted(queue))
    result = []

    while queue:
        node = queue.popleft()
        result.append(node)
        for neighbor in sorted(adj[node]):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # If cycle detected, append remaining in original order
    if len(result) < len(selected_skill_ids):
        remaining = [sid for sid in selected_skill_ids if sid not in result]
        result.extend(remaining)

    return result


# ---------------------------------------------------------------------------
# Chain selection
# ---------------------------------------------------------------------------

def select_chain(skills: list, links_data: dict, answers: dict, max_skills: int = 10) -> list:
    """
    Select the best skill chain for the user's task.
    Returns a list of skill dicts sorted by execution order.
    """
    # Score all skills
    scored = []
    for skill in skills:
        s = score_skill(skill, answers, links_data)
        scored.append((s, skill))

    # Sort by score descending
    scored.sort(key=lambda x: x[0], reverse=True)

    # Select top skills
    selected = []
    for score_val, skill in scored:
        if len(selected) >= max_skills:
            break
        if score_val > 0.1:  # Minimum relevance threshold
            selected.append(skill)

    # Get selected IDs
    selected_ids = [s["id"] for s in selected]

    # Resolve dependency order
    ordered_ids = resolve_dependencies(selected_ids, links_data)

    # Reorder skills by dependency order
    skill_map = {s["id"]: s for s in selected}
    ordered_skills = [skill_map[sid] for sid in ordered_ids if sid in skill_map]

    # Add score to each skill for reporting
    score_map = {s["id"]: score_val for score_val, s in scored}
    for skill in ordered_skills:
        skill["_selection_score"] = score_map.get(skill["id"], 0.0)

    return ordered_skills


# ---------------------------------------------------------------------------
# Questionnaire flow
# ---------------------------------------------------------------------------

def run_questionnaire() -> dict:
    """
    Run the interactive questionnaire, asking one question at a time.
    Returns the answers dict.
    """
    answers = {}
    print("\n" + "=" * 60)
    print("SKILL VAULT — AGENT INTERVIEW (Questionnaire Mode)")
    print("=" * 60)
    print("I'll ask you a few questions to find the right skills.")
    print("Answer each one, or press Enter to skip.\n")

    for q in QUESTIONS:
        print(f"Q: {q['question']}")
        if q.get("help"):
            print(f"   ({q['help']})")
        answer = input("   > ").strip()
        answers[q["id"]] = answer if answer else ""
        print()

    return answers


def run_followups_mode(initial_task: str, skills: list) -> dict:
    """
    Follow-ups mode: minimal questioning. Analyze the initial task,
    ask only 1-2 clarifying questions if ambiguous.
    """
    answers = {
        "domain": "",
        "output": "",
        "style": "",
        "constraints": "",
        "depth": "",
    }

    task_lower = initial_task.lower()

    # Auto-detect domain from task text
    for domain_cat, keywords in DOMAIN_KEYWORDS.items():
        for kw in keywords:
            if kw in task_lower:
                answers["domain"] = domain_cat
                break
        if answers["domain"]:
            break

    # Auto-detect output from task text
    for output_cat, keywords in OUTPUT_KEYWORDS.items():
        for kw in keywords:
            if kw in task_lower:
                answers["output"] = output_cat
                break
        if answers["output"]:
            break

    # Auto-detect style from task text
    for style_cat, keywords in STYLE_KEYWORDS.items():
        for kw in keywords:
            if kw in task_lower:
                answers["style"] = style_cat
                break
        if answers["style"]:
            break

    # Determine if we need follow-up questions
    missing = [k for k, v in answers.items() if not v]

    if not missing:
        print("\n[Follow-ups mode] Task fully understood from description. No questions needed.\n")
        return answers

    print("\n" + "=" * 60)
    print("SKILL VAULT — AGENT INTERVIEW (Follow-ups Mode)")
    print("=" * 60)
    print("I understood most of your task. I just need 1-2 clarifications.\n")

    # Only ask about missing critical fields
    priority_fields = ["domain", "output", "style"]
    for field in priority_fields:
        if field in missing:
            q = next(q for q in QUESTIONS if q["id"] == field)
            print(f"Q: {q['question']}")
            answer = input("   > ").strip()
            answers[field] = answer if answer else ""
            print()

    return answers


# ---------------------------------------------------------------------------
# Justification generation
# ---------------------------------------------------------------------------

def generate_justification(skill: dict, answers: dict, position: int, total: int) -> str:
    """
    Generate a human-readable justification for why this skill was selected.
    """
    parts = []
    skill_id = skill["id"]
    skill_name = skill["name"]
    skill_category = skill.get("category", "General")
    skill_desc = skill.get("description", "")
    skill_tags = skill.get("tags", [])
    score = skill.get("_selection_score", 0.0)

    parts.append(f"#{position} of {total}: {skill_name}")
    parts.append(f"   Category: {skill_category}")
    parts.append(f"   Relevance score: {score:.2f}")

    # Why this skill matches
    reasons = []
    user_domain = answers.get("domain", "").lower()
    user_output = answers.get("output", "").lower()
    user_style = answers.get("style", "").lower()
    all_text = f"{user_domain} {user_output} {user_style}"

    for tag in skill_tags[:5]:
        if tag.lower() in all_text:
            reasons.append(f"tag '{tag}' matches your task")

    if skill_category.lower() in all_text:
        reasons.append(f"category '{skill_category}' matches your domain")

    if reasons:
        parts.append(f"   Match reasons: {', '.join(reasons)}")

    # Related skills
    related = skill.get("related", [])
    if related:
        related_names = [r["skill_name"] for r in related[:3]]
        parts.append(f"   Connects to: {', '.join(related_names)}")

    # Inputs/outputs
    if skill.get("inputs"):
        parts.append(f"   Requires: {', '.join(skill['inputs'])}")
    if skill.get("outputs"):
        parts.append(f"   Produces: {', '.join(skill['outputs'])}")

    # Allowed tools
    if skill.get("allowed_tools"):
        parts.append(f"   Tools: {', '.join(skill['allowed_tools'][:3])}")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Phase 3 Agent Integration: intent parsing, questionnaire, skill selection"
    )
    parser.add_argument(
        "--index",
        default=r"C:\Users\Tharoon\Downloads\skills-index.json",
        help="Path to skills-index.json",
    )
    parser.add_argument(
        "--links",
        default=r"C:\Users\Tharoon\Downloads\skills-links.json",
        help="Path to skills-links.json",
    )
    parser.add_argument(
        "--task",
        default=None,
        help="User task description (if not provided, runs interactive questionnaire)",
    )
    parser.add_argument(
        "--mode",
        choices=["questionnaire", "followups"],
        default="questionnaire",
        help="Interview mode: questionnaire (default) or followups",
    )
    parser.add_argument(
        "--max-skills",
        type=int,
        default=10,
        help="Maximum number of skills to select (default: 10)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output file for the selection result (JSON)",
    )
    args = parser.parse_args()

    index_path = args.index
    links_path = args.links

    # Load skills index
    try:
        with open(index_path, "r", encoding="utf-8") as f:
            index_data = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Index file not found: {index_path}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in index file: {exc}", file=sys.stderr)
        sys.exit(1)

    skills = index_data.get("skills", [])
    print(f"[Phase 3] Agent Integration & Selection")
    print(f"  Loaded {len(skills)} skills from index")

    # Load links
    links_data = {"links": []}
    if os.path.isfile(links_path):
        try:
            with open(links_path, "r", encoding="utf-8") as f:
                links_data = json.load(f)
        except Exception:
            pass
    print(f"  Loaded {len(links_data.get('links', []))} links from connection graph")

    # Get answers
    if args.task:
        # Non-interactive mode: use followups with task description
        answers = run_followups_mode(args.task, skills)
        print(f"  Task: {args.task}")
    else:
        # Interactive questionnaire mode
        answers = run_questionnaire()

    # Select chain
    selected = select_chain(skills, links_data, answers, max_skills=args.max_skills)

    # Build result
    result = {
        "schema_version": "1.0",
        "task": args.task or "",
        "mode": args.mode,
        "answers": answers,
        "total_skills_evaluated": len(skills),
        "total_skills_selected": len(selected),
        "selection_chain": [],
    }

    for i, skill in enumerate(selected, 1):
        justification = generate_justification(skill, answers, i, len(selected))
        chain_entry = {
            "position": i,
            "skill_id": skill["id"],
            "skill_name": skill["name"],
            "category": skill.get("category", "General"),
            "relevance_score": skill.get("_selection_score", 0.0),
            "description": skill.get("description", ""),
            "folder": skill.get("folder", ""),
            "path": skill.get("path", ""),
            "allowed_tools": skill.get("allowed_tools", []),
            "inputs": skill.get("inputs", []),
            "outputs": skill.get("outputs", []),
            "related": skill.get("related", []),
            "justification": justification,
        }
        result["selection_chain"].append(chain_entry)

    # Print results
    print(f"\n{'=' * 60}")
    print(f"SKILL SELECTION RESULT")
    print(f"{'=' * 60}")
    print(f"Task: {args.task or '(interactive)'}")
    print(f"Mode: {args.mode}")
    print(f"Skills evaluated: {len(skills)}")
    print(f"Skills selected: {len(selected)}")
    print()

    for entry in result["selection_chain"]:
        print(entry["justification"])
        print()

    # Write output
    if args.output:
        output_dir = os.path.dirname(args.output)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"Result saved to: {args.output}")
    else:
        # Print as JSON to stdout
        print(json.dumps(result, indent=2, ensure_ascii=False))

    print(f"\n[Phase 3] Agent Integration & Selection complete.")


if __name__ == "__main__":
    main()
