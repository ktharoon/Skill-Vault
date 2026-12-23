"""Skill Pack export/import system.

Export a skill folder (SKILL.md + all files) into a .skillpack ZIP archive
with a manifest.json, and import skill packs back into a skills root.
"""

import json
import os
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path


FRONTMATTER_PATTERN = re.compile(r"---\n(.*?)\n---", re.DOTALL)


def _parse_frontmatter(md_path: Path) -> dict:
    """Extract YAML frontmatter fields from a SKILL.md file."""
    try:
        with open(md_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception:
        return {}

    if not content.startswith("---\n"):
        return {}

    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return {}

    fm_block = match.group(1)
    fields = {}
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
    return fields


def _infer_category(folder_name: str) -> str:
    """Infer a category from the folder name prefix."""
    lower = folder_name.lower()
    prefixes = {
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
    for prefix in sorted(prefixes.keys(), key=len, reverse=True):
        if lower.startswith(prefix):
            return prefixes[prefix]

    # Fallback: title-case the folder name
    cleaned = re.sub(r"[\s_\-]+", " ", folder_name.strip())
    cleaned = re.sub(r"^\d+\s*", "", cleaned).strip()
    if not cleaned:
        return "Uncategorized"
    words = []
    for word in cleaned.split():
        if word.upper() in ("API", "UI", "UX", "3D", "2D", "CLI", "SDK", "GPU", "CPU"):
            words.append(word.upper())
        else:
            words.append(word.capitalize())
    return " ".join(words)


def export_skill_pack(skill_id: str, skills_root: str, output_path: str = None) -> str:
    """Export a skill folder into a .skillpack ZIP archive.

    Reads the skill folder (SKILL.md + all files), creates a manifest.json
    with metadata, and zips everything into a .skillpack file.

    Args:
        skill_id: The skill folder name (e.g., "clean").
        skills_root: Path to the folder containing skill subfolders.
        output_path: Optional output path for the .skillpack file.
                     Defaults to <cwd>/<skill_id>.skillpack.

    Returns:
        The absolute path to the created .skillpack file.

    Raises:
        FileNotFoundError: If the skill folder or SKILL.md is missing.
    """
    skills_root = Path(skills_root)
    skill_folder = skills_root / skill_id
    skill_md = skill_folder / "SKILL.md"

    if not skill_folder.is_dir():
        raise FileNotFoundError(f"Skill folder not found: {skill_folder}")
    if not skill_md.is_file():
        raise FileNotFoundError(f"SKILL.md not found in: {skill_folder}")

    # Parse frontmatter for metadata
    fm = _parse_frontmatter(skill_md)
    name = fm.get("name", skill_id)
    description = fm.get("description", "")
    category = fm.get("category") or _infer_category(skill_id)
    tags = []
    tags_raw = fm.get("tags", "")
    if tags_raw:
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

    manifest = {
        "schema_version": "1.0",
        "skill_id": skill_id,
        "name": name,
        "description": description,
        "category": category,
        "tags": tags,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "source_folder": str(skill_folder),
    }

    # Determine output path
    if output_path is None:
        output_path = Path.cwd() / f"{skill_id}.skillpack"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build the ZIP archive
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Write manifest.json at the root
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))

        # Write all skill folder files, preserving relative paths
        for file_path in sorted(skill_folder.rglob("*")):
            if file_path.is_file():
                arcname = f"skill/{file_path.relative_to(skill_folder)}"
                zf.write(file_path, arcname)

    return str(output_path.resolve())


def import_skill_pack(skill_pack_path: str, skills_root: str) -> str:
    """Import a .skillpack file into the skills root.

    Unzips the archive, validates manifest.json, copies the skill folder
    into skills_root, and returns the imported skill_id.

    Args:
        skill_pack_path: Path to the .skillpack file.
        skills_root: Path to the folder where skill subfolders live.

    Returns:
        The imported skill_id (folder name).

    Raises:
        FileNotFoundError: If the .skillpack file is missing.
        ValueError: If the archive is missing manifest.json.
        FileExistsError: If a skill with the same ID already exists.
    """
    skill_pack_path = Path(skill_pack_path)
    skills_root = Path(skills_root)

    if not skill_pack_path.is_file():
        raise FileNotFoundError(f"Skill pack not found: {skill_pack_path}")

    skills_root.mkdir(parents=True, exist_ok=True)

    import tempfile
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        with zipfile.ZipFile(skill_pack_path, "r") as zf:
            zf.extractall(tmp_path)

        # Validate manifest.json exists at the root
        manifest_path = tmp_path / "manifest.json"
        if not manifest_path.is_file():
            raise ValueError("Skill pack is missing manifest.json")

        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        skill_id = manifest["skill_id"]
        target_folder = skills_root / skill_id

        if target_folder.exists():
            raise FileExistsError(
                f"Skill '{skill_id}' already exists in {skills_root}"
            )

        # Copy the skill folder contents
        skill_src = tmp_path / "skill"
        if not skill_src.is_dir():
            raise ValueError("Skill pack is missing skill/ folder")

        target_folder.mkdir(parents=True, exist_ok=True)
        for file_path in sorted(skill_src.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(skill_src)
                dest = target_folder / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(file_path.read_bytes())

    return skill_id


def list_skill_pack_contents(skill_pack_path: str) -> dict:
    """List the contents of a .skillpack file without extracting it.

    Returns a dict with manifest info and file listing.
    """
    skill_pack_path = Path(skill_pack_path)
    if not skill_pack_path.is_file():
        raise FileNotFoundError(f"Skill pack not found: {skill_pack_path}")

    with zipfile.ZipFile(skill_pack_path, "r") as zf:
        names = zf.namelist()
        manifest = None
        if "manifest.json" in names:
            manifest = json.loads(zf.read("manifest.json"))

        files = [n for n in names if not n.endswith("/") and n != "manifest.json"]

    return {
        "manifest": manifest,
        "files": files,
        "total_files": len(files),
    }
