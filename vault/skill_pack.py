"""Skill pack export/import for Skill Vault.

A .skillpack is a ZIP archive containing:
- SKILL.md — the skill's documentation with YAML frontmatter
- skill.json — structured metadata (id, name, description, category, tags, inputs, outputs, allowed_tools, listens_to, emits)
- Any additional files referenced by the skill
"""

import json
import os
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Frontmatter parsing
# ---------------------------------------------------------------------------

FRONTMATTER_PATTERN = re.compile(r"---\n(.*?)\n---", re.DOTALL)


def parse_skill_md(file_path: Path) -> Tuple[Dict[str, str], str]:
    """Parse a SKILL.md file.

    Returns:
        (frontmatter_dict, body_text)
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except FileNotFoundError:
        return {}, ""

    if not content.startswith("---\n"):
        return {}, content

    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return {}, content

    fm_block = match.group(1)
    body = content[match.end():]

    fields: Dict[str, str] = {}
    for line in fm_block.split("\n"):
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        # Strip surrounding quotes
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        fields[key] = val

    return fields, body


def build_skill_json(skill_id: str, frontmatter: Dict[str, str], extra_files: List[str]) -> Dict[str, Any]:
    """Construct skill.json metadata from frontmatter."""
    def _parse_list(val: str) -> List[str]:
        if not val:
            return []
        return [t.strip() for t in val.strip("[]").split(",") if t.strip()]

    return {
        "id": skill_id,
        "name": frontmatter.get("name", skill_id),
        "description": frontmatter.get("description", ""),
        "category": frontmatter.get("category", "General"),
        "tags": _parse_list(frontmatter.get("tags", "")),
        "allowed_tools": _parse_list(frontmatter.get("allowed-tools", "")),
        "inputs": _parse_list(frontmatter.get("inputs", "")),
        "outputs": _parse_list(frontmatter.get("outputs", "")),
        "listens_to": _parse_list(frontmatter.get("listens-to", frontmatter.get("listens_to", ""))),
        "emits": _parse_list(frontmatter.get("emits", "")),
        "extra_files": extra_files,
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_skill_pack(skill_id: str, skills_path: str, output_path: Optional[str] = None) -> str:
    """Export a skill folder to a .skillpack ZIP file.

    Args:
        skill_id: The skill folder name (e.g., "awwwards-animations").
        skills_path: Path to the skills root folder.
        output_path: Optional output .skillpack path. Defaults to
            skills_path/skill_id.skillpack.

    Returns:
        The path to the created .skillpack file.
    """
    skills_root = Path(skills_path)
    skill_folder = skills_root / skill_id

    if not skill_folder.is_dir():
        raise FileNotFoundError(f"Skill folder not found: {skill_folder}")

    skill_md = skill_folder / "SKILL.md"
    if not skill_md.is_file():
        raise FileNotFoundError(f"SKILL.md not found in {skill_folder}")

    frontmatter, _ = parse_skill_md(skill_md)

    # Collect extra files (everything except SKILL.md)
    extra_files: List[str] = []
    for item in sorted(skill_folder.iterdir()):
        if item.name == "SKILL.md":
            continue
        if item.is_file():
            extra_files.append(item.name)

    skill_json = build_skill_json(skill_id, frontmatter, extra_files)

    # Determine output path
    if output_path:
        out = Path(output_path)
    else:
        out = skills_root / f"{skill_id}.skillpack"

    out.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        # Add SKILL.md
        zf.write(skill_md, arcname="SKILL.md")
        # Add skill.json
        zf.writestr("skill.json", json.dumps(skill_json, indent=2, ensure_ascii=False))
        # Add extra files
        for fname in extra_files:
            fpath = skill_folder / fname
            if fpath.is_file():
                zf.write(fpath, arcname=fname)

    return str(out)


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def import_skill_pack(skill_pack_path: str, skills_path: Optional[str] = None) -> str:
    """Import a .skillpack ZIP file into the skills folder.

    Args:
        skill_pack_path: Path to the .skillpack file.
        skills_path: Path to the skills root folder. Defaults to
            C:\\Users\\Tharoon\\Downloads\\skills.

    Returns:
        The imported skill ID.
    """
    pack = Path(skill_pack_path)
    if not pack.is_file():
        raise FileNotFoundError(f"Skill pack not found: {pack}")

    if skills_path:
        skills_root = Path(skills_path)
    else:
        skills_root = Path(r"C:\Users\Tharoon\Downloads\skills")

    skills_root.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(pack, "r") as zf:
        # Read skill.json for metadata
        try:
            skill_json = json.loads(zf.read("skill.json"))
        except KeyError:
            raise ValueError("skill.json not found in skill pack")
        except json.JSONDecodeError as e:
            raise ValueError(f"invalid skill.json: {e}")

        skill_id = skill_json.get("id", pack.stem)

        # Read SKILL.md
        try:
            skill_md = zf.read("SKILL.md").decode("utf-8")
        except KeyError:
            raise ValueError("SKILL.md not found in skill pack")

        # Extract extra files
        extra_files = skill_json.get("extra_files", [])
        for fname in extra_files:
            try:
                data = zf.read(fname)
            except KeyError:
                continue
            # Write to skill folder
            target = skills_root / skill_id
            target.mkdir(parents=True, exist_ok=True)
            (target / fname).write_bytes(data)

        # Write SKILL.md
        target = skills_root / skill_id
        target.mkdir(parents=True, exist_ok=True)
        (target / "SKILL.md").write_text(skill_md, encoding="utf-8")

        # Write skill.json back
        (target / "skill.json").write_text(
            json.dumps(skill_json, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    return skill_id