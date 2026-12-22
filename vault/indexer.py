#!/usr/bin/env python3
"""
Phase 1: Skill Indexer & Onboarding
Scans a user's local skill folders, parses SKILL.md frontmatter,
auto-categorizes each skill, and outputs skills-index.json.

Usage:
    python phase1_indexer.py --skills-root "C:\\Users\\Tharoon\\Downloads\\skills" --output "C:\\Users\\Tharoon\\Downloads\\skills-index.json"
"""

import os
import re
import json
import sys
import argparse
from pathlib import Path


# ---------------------------------------------------------------------------
# Category inference
# ---------------------------------------------------------------------------

PREFIX_CATEGORIES = {
    "3d-": "3D & Materials",
    "gamedev-": "Game Development",
    "illustration-": "Illustration",
    "higgsfield-": "Higgsfield",
    "build-game-": "Game Development",
    "build-": "Web / Build Tools",
    "design-": "Design",
    "webgl-": "WebGL",
    "threejs-": "Three.js",
    "gsap-": "Animation",
    "scroll-": "Animation",
    "workflow-": "Workflow",
    "css-": "CSS Techniques",
    "image-": "Images / Assets",
    "video-": "Video",
    "pdf-": "PDF",
    "xlsx-": "Spreadsheets",
    "docx-": "Word Documents",
    "pptx-": "Presentations",
    "game-dev-": "Game Development",
}

# Body-text keyword scoring (fallback for vague folder names)
BODY_KEYWORD_CATEGORIES = {
    "Animation": ["gsap", "lenis", "scrolltrigger", "motion", "animation", "framer motion", "usegsap", "scroll"],
    "3D & Materials": ["three.js", "meshphysicalmaterial", "shader", "geometry", "gltf", "gltf", "gltf", "procedural", "wood", "cloth", "metal", "paper", "material"],
    "3D & WebGL": ["three.js", "webgl", "gltf", "scene", "camera", "renderer", "orbitcontrols", "3d"],
    "Game Development": ["godot", "unity", "unreal", "npc", "inventory", "tilemap", "game", "enemy", "combat", "pathfinding"],
    "Web UI": ["react", "vue", "svelte", "tailwind", "landing page", "ui", "interface", "frontend", "dashboard"],
    "Browser Automation": ["playwright", "browser", "snapshot", "click", "dom", "webpage", "automation"],
    "PDF": ["pdf", "pypdf", "reportlab", "fitz"],
    "Spreadsheets": ["xlsx", "csv", "pandas", "spreadsheet", "openpyxl"],
    "Word Documents": ["docx", "python-docx", "word"],
    "Presentations": ["pptx", "python-pptx", "powerpoint", "slide"],
    "Video": ["ffmpeg", "video", "recording", "video-recording"],
    "QA / Audit": ["audit", "review", "test", "testing", "verify", "validation"],
    "Graphics / Shaders": ["shader", "glsl", "hlsl", "canvas", "webgl", "pixel"],
    "Workflow": ["workflow", "pipeline", "automation", "task", "script"],
    "Design": ["design", "typography", "color", "layout", "brand", "aesthetic"],
    "Illustration": ["illustration", "drawing", "sketch", "art", "visual"],
    "Higgsfield": ["higgsfield", "brandkit", "generate", "marketplace", "soul-id"],
    "Images / Assets": ["image", "asset", "unsplash", "aura", "photo", "sprite"],
    "CSS Techniques": ["css", "stylesheet", "styling", "grid", "flexbox"],
}


def score_categories_from_text(description: str, body_text: str) -> dict:
    """
    Score each category based on keyword matches in description + body text.
    Returns a dict of {category: score}.
    """
    combined = (description + " " + body_text).lower()
    scores = {}

    for category, keywords in BODY_KEYWORD_CATEGORIES.items():
        score = 0
        for keyword in keywords:
            if keyword.lower() in combined:
                score += 1
        if score > 0:
            scores[category] = score

    return scores


def infer_category(folder_name: str, description: str = "", body_text: str = "") -> str:
    """
    Infer a human-readable category using a hybrid approach:
    1. Folder-name prefix match (highest confidence)
    2. Body-text keyword scoring (fallback for vague names)
    3. "Uncategorized" if nothing matches
    """
    lower = folder_name.lower()

    # Step 1: Check specific prefixes first (longest/most specific wins)
    for prefix in sorted(PREFIX_CATEGORIES.keys(), key=len, reverse=True):
        if lower.startswith(prefix):
            return PREFIX_CATEGORIES[prefix]

    # Step 2: Score categories based on description + body text keywords
    if description or body_text:
        scores = score_categories_from_text(description, body_text)
        if scores:
            best_category = max(scores, key=scores.get)
            best_score = scores[best_category]
            # Only accept if score is meaningful (at least 1 keyword match)
            if best_score >= 1:
                return best_category

    # Step 3: Auto-create a category from the folder name
    # (e.g., "quantum-knitting" -> "Quantum Knitting", "my-custom-tool" -> "My Custom Tool")
    return folder_name_to_category(folder_name)


def folder_name_to_category(folder_name: str) -> str:
    """
    Convert a skill folder name into a human-readable category.
    Handles hyphens, underscores, numbers, and mixed case.
    """
    # Replace separators with spaces, remove leading digits/dashes
    cleaned = re.sub(r'[\s_\-]+', ' ', folder_name.strip())
    cleaned = re.sub(r'^\d+\s*', '', cleaned)  # remove leading numbers like "2-video"
    cleaned = cleaned.strip()

    if not cleaned:
        return "Uncategorized"

    # Title-case each word for readability
    words = cleaned.split()
    title_words = []
    for word in words:
        # Keep known acronyms uppercase
        if word.upper() in ("API", "UI", "UX", "3D", "2D", "CLI", "SDK", "GPU", "CPU"):
            title_words.append(word.upper())
        else:
            title_words.append(word.capitalize())

    return " ".join(title_words)


# ---------------------------------------------------------------------------
# Frontmatter parsing
# ---------------------------------------------------------------------------

FRONTMATTER_PATTERN = re.compile(r"---\n(.*?)\n---", re.DOTALL)


def parse_frontmatter(md_path: str) -> dict:
    """
    Extract YAML frontmatter fields from a SKILL.md file.
    Returns a dict with keys: name, description, allowed_tools, inputs, outputs,
    listens_to, emits. Missing fields default to empty string or empty list.
    """
    try:
        with open(md_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception as exc:
        return {
            "name": "",
            "description": "",
            "allowed_tools": [],
            "inputs": [],
            "outputs": [],
            "listens_to": [],
            "emits": [],
            "parse_error": str(exc),
        }

    if not content.startswith("---\n"):
        return {
            "name": "",
            "description": "",
            "allowed_tools": [],
            "inputs": [],
            "outputs": [],
            "listens_to": [],
            "emits": [],
            "parse_error": "no frontmatter block found",
        }

    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return {
            "name": "",
            "description": "",
            "allowed_tools": [],
            "inputs": [],
            "outputs": [],
            "listens_to": [],
            "emits": [],
            "parse_error": "malformed frontmatter block",
        }

    fm_block = match.group(1)
    fields = {
        "name": "",
        "description": "",
        "allowed_tools": [],
        "inputs": [],
        "outputs": [],
        "listens_to": [],
        "emits": [],
    }

    for line in fm_block.split("\n"):
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        # Strip surrounding double or single quotes from YAML string values
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]

        if key in ("allowed-tools", "allowed_tools"):
            fields["allowed_tools"] = [
                t.strip() for t in val.strip("[]").split(",") if t.strip()
            ]
        elif key in ("inputs",):
            fields["inputs"] = [
                t.strip() for t in val.strip("[]").split(",") if t.strip()
            ]
        elif key in ("outputs",):
            fields["outputs"] = [
                t.strip() for t in val.strip("[]").split(",") if t.strip()
            ]
        elif key in ("listens-to", "listens_to"):
            fields["listens_to"] = [
                t.strip() for t in val.strip("[]").split(",") if t.strip()
            ]
        elif key in ("emits",):
            fields["emits"] = [
                t.strip() for t in val.strip("[]").split(",") if t.strip()
            ]
        else:
            fields[key] = val

    return fields


# ---------------------------------------------------------------------------
# Tag extraction from skill body
# ---------------------------------------------------------------------------

TAG_KEYWORDS = [
    "threejs", "three.js", "gsap", "lenis", "react", "next.js", "nextjs",
    "vue", "svelte", "playwright", "python", "flask", "fastapi", "node",
    "godot", "unity", "unreal", "pdf", "docx", "pptx", "xlsx", "csv",
    "stable diffusion", "replicate", "mediapipe", "opencv", "webgl",
    "shader", "blender", "figma", "tailwind", "css", "html", "javascript",
    "typescript", "rust", "go", "java", "c++", "c#", "swift", "kotlin",
]


def extract_tags(description: str, body_text: str) -> list:
    """Extract relevant technology tags from description and body text."""
    combined = (description + " " + body_text).lower()
    found = []
    for tag in TAG_KEYWORDS:
        if tag.lower() in combined and tag not in found:
            found.append(tag)
    return found


def read_skill_body(md_path: str) -> str:
    """Read the body text after the frontmatter closing ---."""
    try:
        with open(md_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception:
        return ""

    # Remove frontmatter block to get body only
    if content.startswith("---\n"):
        match = FRONTMATTER_PATTERN.match(content)
        if match:
            end = match.end()
            return content[end:].strip()
    return content.strip()


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------

def index_skills(skills_root: str) -> dict:
    """
    Scan all skill folders under skills_root, parse each SKILL.md,
    auto-categorize, extract tags, and build the index dict.
    """
    skills = []
    errors = []
    categories = set()
    total_folders = 0
    folders_with_skill_md = 0

    root_path = Path(skills_root)
    if not root_path.exists() or not root_path.is_dir():
        raise FileNotFoundError(f"Skills root not found or not a directory: {skills_root}")

    for entry in sorted(os.listdir(skills_root)):
        folder_path = os.path.join(skills_root, entry)
        if not os.path.isdir(folder_path):
            continue

        total_folders += 1
        md_path = os.path.join(folder_path, "SKILL.md")

        if not os.path.isfile(md_path):
            errors.append({
                "folder": entry,
                "error": "no SKILL.md found",
            })
            continue

        folders_with_skill_md += 1

        # Parse frontmatter
        fields = parse_frontmatter(md_path)

        # Read body for tag extraction
        body_text = read_skill_body(md_path)

        # Determine skill id and name
        skill_id = entry
        skill_name = fields.get("name", "") or entry
        skill_description = fields.get("description", "")

        # Category (hybrid: folder name + body text keywords)
        category = infer_category(entry, skill_description, body_text)
        categories.add(category)

        # Tags
        tags = extract_tags(skill_description, body_text)

        # Full path
        full_path = str(folder_path)

        skills.append({
            "id": skill_id,
            "name": skill_name,
            "description": skill_description,
            "category": category,
            "folder": entry,
            "path": full_path,
            "allowed_tools": fields.get("allowed_tools", []),
            "inputs": fields.get("inputs", []),
            "outputs": fields.get("outputs", []),
            "listens_to": fields.get("listens_to", []),
            "emits": fields.get("emits", []),
            "tags": tags,
            "parse_error": fields.get("parse_error", None),
        })

    # Sort skills alphabetically by name
    skills.sort(key=lambda s: s["name"].lower())

    index = {
        "schema_version": "1.0",
        "total_skills": len(skills),
        "total_folders_scanned": total_folders,
        "folders_with_skill_md": folders_with_skill_md,
        "categories": sorted(categories),
        "category_count": len(categories),
        "skills_root": str(root_path.resolve()),
        "skills": skills,
        "errors": errors,
    }

    return index


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Phase 1 Skill Indexer: scan skill folders and generate skills-index.json"
    )
    parser.add_argument(
        "--skills-root",
        default=r"C:\Users\Tharoon\Downloads\skills",
        help="Root folder containing skill subfolders (default: C:\\Users\\Tharoon\\Downloads\\skills)",
    )
    parser.add_argument(
        "--output",
        default=r"C:\Users\Tharoon\Downloads\skills-index.json",
        help="Output JSON file path (default: C:\\Users\\Tharoon\\Downloads\\skills-index.json)",
    )
    args = parser.parse_args()

    skills_root = args.skills_root
    output_path = args.output

    print(f"[Phase 1] Skill Indexer starting")
    print(f"  Skills root: {skills_root}")
    print(f"  Output file: {output_path}")
    print()

    try:
        index = index_skills(skills_root)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    # Write output JSON
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)

    # Print summary
    print(f"Indexed {index['total_skills']} skills into {output_path}")
    print(f"  Folders scanned: {index['total_folders_scanned']}")
    print(f"  Folders with SKILL.md: {index['folders_with_skill_md']}")
    print(f"  Categories detected ({index['category_count']}): {', '.join(index['categories'])}")

    if index["errors"]:
        print(f"\n  Errors ({len(index['errors'])}):")
        for err in index["errors"]:
            print(f"    - {err['folder']}: {err['error']}")

    # Show a few sample skills
    print("\n  Sample skills:")
    for skill in index["skills"][:5]:
        print(f"    - {skill['name']} ({skill['category']})")

    print(f"\n[Phase 1] Indexer complete.")


if __name__ == "__main__":
    main()
