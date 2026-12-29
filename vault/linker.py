#!/usr/bin/env python3
"""
Phase 2: Connection Network (Bidirectional Graph)
Reads skills-index.json, scans each SKILL.md for cross-references to other
skills, determines relationship types, builds bidirectional links, and outputs
skills-links.json plus an updated skills-index.json with related skill lists.

Usage:
    python phase2_linker.py --index "C:\\Users\\Tharoon\\Downloads\\skills-index.json" --skills-root "C:\\Users\\Tharoon\\Downloads\\skills" --output "C:\\Users\\Tharoon\\Downloads\\skills-links.json"
"""

import os
import re
import json
import sys
import argparse
from pathlib import Path

from vault.paths import skills_path


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

SKILLS_PATH = skills_path()
INDEX_PATH = SKILLS_PATH / "skills-index.json"
LINKS_PATH = SKILLS_PATH / "skills-links.json"

# Parse args to override defaults
_args_parser = argparse.ArgumentParser()
_args_parser.add_argument("--index", default=str(INDEX_PATH))
_args_parser.add_argument("--skills-root", default=str(SKILLS_PATH))
_args_parser.add_argument("--output", default=str(LINKS_PATH))
_args_parser.add_argument("--update-index", action="store_true", default=True)

# ---------------------------------------------------------------------------
# Relationship type detection
# ---------------------------------------------------------------------------

# Patterns that suggest a dependency relationship (A needs B to function)
DEPENDS_ON_PATTERNS = [
    r"depends.{0,30}(on|upon|requires|needs)",
    r"requires.{0,30}([a-z-]+)",
    r"needs.{0,30}([a-z-]+)",
    r"uses.{0,30}([a-z-]+)",
    r"powered by.{0,30}([a-z-]+)",
    r"built on.{0,30}([a-z-]+)",
    r"integration with.{0,30}([a-z-]+)",
]

# Patterns that suggest a reference relationship (A mentions B)
REFERENCES_PATTERNS = [
    r"see.{0,30}([a-z-]+)",
    r"refer.{0,30}([a-z-]+)",
    r"reference.{0,30}([a-z-]+)",
    r"mention.{0,30}([a-z-]+)",
    r"related to.{0,30}([a-z-]+)",
    r"also.{0,20}([a-z-]+)",
]

# Patterns that suggest similarity (A is similar to B)
SIMILAR_TO_PATTERNS = [
    r"similar.{0,30}(to|with|as) [a-z-]+",
    r"like [a-z-]+",
    r"alternative to [a-z-]+",
    r"instead of [a-z-]+",
]

# Patterns that suggest part-of (A is a module/component of B)
PART_OF_PATTERNS = [
    r"part of [a-z-]+",
    r"module of [a-z-]+",
    r"component of [a-z-]+",
    r"sub-skill of [a-z-]+",
]


def detect_relationship_type(context_window: str, target_skill_id: str) -> str:
    """
    Given a text window around a skill mention, determine the relationship type.
    Returns one of: 'depends-on', 'references', 'similar-to', 'part-of', 'related'.
    """
    window_lower = context_window.lower()
    target_lower = target_skill_id.lower()

    # Check part-of first (most specific)
    for pattern in PART_OF_PATTERNS:
        if re.search(pattern, window_lower):
            return "part-of"

    # Check depends-on
    for pattern in DEPENDS_ON_PATTERNS:
        if re.search(pattern, window_lower):
            return "depends-on"

    # Check similar-to
    for pattern in SIMILAR_TO_PATTERNS:
        if re.search(pattern, window_lower):
            return "similar-to"

    # Check references
    for pattern in REFERENCES_PATTERNS:
        if re.search(pattern, window_lower):
            return "references"

    # Default fallback
    return "references"


def find_skill_mentions(text: str, skill_ids: list) -> list:
    """
    Find all mentions of skill IDs in text.
    Returns a list of (skill_id, start_pos, end_pos, context_window) tuples.
    Uses word-boundary-aware matching to avoid false positives (e.g., 'gsap' matching inside 'gsap-plugin').
    """
    mentions = []
    text_lower = text.lower()

    for skill_id in skill_ids:
        target_lower = skill_id.lower()
        # Build a regex that matches the skill ID as a word boundary
        # Hyphens are treated as word characters for matching purposes
        pattern = r"(?<![\w-])" + re.escape(target_lower) + r"(?![\w-])"
        for match in re.finditer(pattern, text_lower):
            start = match.start()
            end = match.end()
            # Extract context window (100 chars before, 100 after)
            context_start = max(0, start - 100)
            context_end = min(len(text), end + 100)
            context = text[context_start:context_end]
            mentions.append({
                "skill_id": skill_id,
                "start": start,
                "end": end,
                "context": context,
            })

    # Sort by position
    mentions.sort(key=lambda m: m["start"])
    return mentions


# ---------------------------------------------------------------------------
# Link building
# ---------------------------------------------------------------------------

def build_links(skills: list, skills_root: str) -> dict:
    """
    Build bidirectional links between skills based on SKILL.md text analysis.
    Returns a dict with 'links' and 'skills_with_links'.
    """
    skill_id_set = {s["id"] for s in skills}
    skill_by_id = {s["id"]: s for s in skills}

    # Collect raw links: (source_id, target_id, relationship_type, confidence)
    raw_links = []

    for skill in skills:
        skill_id = skill["id"]
        md_path = os.path.join(skills_root, skill_id, "SKILL.md")

        if not os.path.isfile(md_path):
            continue

        try:
            with open(md_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception:
            continue

        # Remove frontmatter to analyze body text only
        body = content
        if content.startswith("---\n"):
            match = re.match(r"---\n(.*?)\n---", content, re.DOTALL)
            if match:
                body = content[match.end():]

        mentions = find_skill_mentions(body, list(skill_id_set - {skill_id}))

        for mention in mentions:
            target_id = mention["skill_id"]
            context = mention["context"]
            rel_type = detect_relationship_type(context, target_id)
            confidence = 0.7  # Base confidence for auto-detected links

            raw_links.append({
                "source": skill_id,
                "target": target_id,
                "type": rel_type,
                "confidence": confidence,
                "source_context": context[:200],
            })

    # Deduplicate: if same source->target appears multiple times, keep the highest confidence
    deduped = {}
    for link in raw_links:
        key = (link["source"], link["target"])
        if key not in deduped or link["confidence"] > deduped[key]["confidence"]:
            deduped[key] = link

    # Build bidirectional graph
    links = []
    for key, link in deduped.items():
        source, target = key
        rel_type = link["type"]

        # Forward link
        links.append({
            "from": source,
            "to": target,
            "type": rel_type,
            "confidence": link["confidence"],
            "auto_detected": True,
        })

        # Bidirectional reverse link
        reverse_type = get_reverse_type(rel_type)
        links.append({
            "from": target,
            "to": source,
            "type": reverse_type,
            "confidence": link["confidence"],
            "auto_detected": True,
        })

    # Count skills with links
    skills_with_links = set()
    for link in links:
        skills_with_links.add(link["from"])
        skills_with_links.add(link["to"])

    return {
        "schema_version": "1.0",
        "total_links": len(links),
        "skills_with_links": len(skills_with_links),
        "links": sorted(links, key=lambda l: (l["from"], l["to"])),
    }


def get_reverse_type(rel_type: str) -> str:
    """Return the reverse relationship type for bidirectional links."""
    reverse_map = {
        "depends-on": "referenced-by",
        "references": "referenced-by",
        "similar-to": "similar-to",
        "part-of": "has-part",
        "related": "related",
    }
    return reverse_map.get(rel_type, "referenced-by")


def build_skill_related_lists(skills: list, links: list) -> dict:
    """
    Build a mapping of skill_id -> list of related skill entries.
    Each entry includes the target skill id, name, relationship type, and direction.
    """
    related_map = {s["id"]: [] for s in skills}
    skill_name_map = {s["id"]: s["name"] for s in skills}

    for link in links:
        source = link["from"]
        target = link["to"]
        rel_type = link["type"]

        related_map[source].append({
            "skill_id": target,
            "skill_name": skill_name_map.get(target, target),
            "relationship": rel_type,
            "direction": "outgoing",
        })

    return related_map


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Phase 2 Connection Network: build bidirectional skill graph from SKILL.md references"
    )
    parser.add_argument(
        "--index",
        default=str(INDEX_PATH),
        help=f"Path to skills-index.json (default: {INDEX_PATH})",
    )
    parser.add_argument(
        "--skills-root",
        default=r"C:\Users\Tharoon\Downloads\skills",
        help="Root folder containing skill subfolders (default: C:\\Users\\Tharoon\\Downloads\\skills)",
    )
    parser.add_argument(
        "--output",
        default=r"C:\Users\Tharoon\Downloads\skills-links.json",
        help="Output links JSON file path (default: C:\\Users\\Tharoon\\Downloads\\skills-links.json)",
    )
    parser.add_argument(
        "--update-index",
        action="store_true",
        default=True,
        help="Also update skills-index.json with related skill lists (default: True)",
    )
    args = parser.parse_args()

    index_path = args.index
    skills_root = args.skills_root
    output_path = args.output

    print(f"[Phase 2] Connection Network starting")
    print(f"  Index file: {index_path}")
    print(f"  Skills root: {skills_root}")
    print(f"  Output file: {output_path}")
    print()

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
    print(f"  Loaded {len(skills)} skills from index")

    # Build links
    link_data = build_links(skills, skills_root)

    # Build related lists for each skill
    related_map = build_skill_related_lists(skills, link_data["links"])

    # Update skills with related lists
    for skill in skills:
        skill_id = skill["id"]
        skill["related"] = related_map.get(skill_id, [])

    # Write links output
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(link_data, f, indent=2, ensure_ascii=False)

    # Optionally update the index with related lists
    if args.update_index:
        index_data["skills"] = skills
        index_data["total_skills_with_relations"] = link_data["skills_with_links"]
        index_data["total_relations"] = link_data["total_links"]
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False)

    # Print summary
    print(f"Built {link_data['total_links']} bidirectional links")
    print(f"  Skills with relations: {link_data['skills_with_links']}")
    print(f"  Skills without relations: {len(skills) - link_data['skills_with_links']}")
    print(f"  Output written to: {output_path}")

    if args.update_index:
        print(f"  Updated index: {index_path}")

    # Show top connected skills (hubs)
    from collections import Counter
    connection_counts = Counter()
    for link in link_data["links"]:
        connection_counts[link["from"]] += 1

    print("\n  Top connected skills (hubs):")
    for skill_id, count in connection_counts.most_common(10):
        skill_name = next((s["name"] for s in skills if s["id"] == skill_id), skill_id)
        print(f"    - {skill_name} ({skill_id}): {count} connections")

    print(f"\n[Phase 2] Connection Network complete.")


if __name__ == "__main__":
    main()
