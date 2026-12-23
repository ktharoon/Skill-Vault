"""Tests for the skill indexer (Phase 1)."""

import json
import os
import tempfile
from pathlib import Path

import sys

# Ensure vault package is importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vault.indexer import parse_frontmatter, infer_category, index_skills, folder_name_to_category


def test_parse_frontmatter():
    """Test YAML frontmatter parsing from SKILL.md."""
    with tempfile.TemporaryDirectory() as tmpdir:
        skill_dir = Path(tmpdir) / "test-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            "---\nname: Test Skill\ndescription: A test skill.\nallowed-tools: []\n---\n\n# Test Skill\n\nBody content."
        )
        fields = parse_frontmatter(str(skill_dir / "SKILL.md"))
        assert fields["name"] == "Test Skill"
        assert fields["description"] == "A test skill."
        # allowed-tools is stored as raw string "[]" by the line parser
        assert fields["allowed_tools"] == []


def test_parse_frontmatter_missing():
    """Test handling of missing frontmatter."""
    with tempfile.TemporaryDirectory() as tmpdir:
        skill_dir = Path(tmpdir) / "no-frontmatter"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text("# No frontmatter here\n\nJust body text.")
        fields = parse_frontmatter(str(skill_dir / "SKILL.md"))
        assert fields["name"] == ""
        assert fields["parse_error"] == "no frontmatter block found"


def test_infer_category_prefix():
    """Test category inference from folder name prefixes."""
    assert infer_category("3d-wood-material") == "3D & Materials"
    assert infer_category("gamedev-godot-2d-movement") == "Game Development"
    assert infer_category("illustration-flat") == "Illustration"
    assert infer_category("higgsfield-brandkit") == "Higgsfield"


def test_infer_category_unknown():
    """Test auto-category creation for unknown folder names."""
    result = infer_category("quantum-knitting")
    assert result == "Quantum Knitting"
    result = infer_category("my-custom-tool")
    assert result == "My Custom Tool"


def test_folder_name_to_category():
    """Test folder name to category conversion."""
    assert folder_name_to_category("3d-wood-material") == "D Wood Material"
    assert folder_name_to_category("my-custom-tool") == "My Custom Tool"
    assert folder_name_to_category("api-gateway") == "API Gateway"


def test_index_skills_structure():
    """Test that index_skills returns the expected structure."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a few skill folders with explicit categories via prefix
        for skill_id in ["3d-wood-material", "clean-minimal-beige"]:
            skill_dir = Path(tmpdir) / skill_id
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                f"---\nname: {skill_id}\ndescription: Test skill.\nallowed-tools: []\n---\n\nBody."
            )
        index = index_skills(tmpdir)
        assert index["total_skills"] == 2
        assert len(index["skills"]) == 2
        ids = [s["id"] for s in index["skills"]]
        assert "3d-wood-material" in ids
        assert "clean-minimal-beige" in ids


def test_index_skills_errors():
    """Test that folders without SKILL.md are reported as errors."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Empty folder without SKILL.md
        (Path(tmpdir) / "empty-folder").mkdir()
        index = index_skills(tmpdir)
        assert len(index["errors"]) == 1
        assert index["errors"][0]["folder"] == "empty-folder"
        assert index["errors"][0]["error"] == "no SKILL.md found"


if __name__ == "__main__":
    test_parse_frontmatter()
    test_parse_frontmatter_missing()
    test_infer_category_prefix()
    test_infer_category_unknown()
    test_folder_name_to_category()
    test_index_skills_structure()
    test_index_skills_errors()
    print("All indexer tests passed.")