"""Tests for the skill linker (Phase 2)."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vault.linker import find_skill_mentions, detect_relationship_type, build_links


def test_find_skill_mentions():
    """Test that skill mentions are found in text."""
    text = "This skill uses gsap and lenis for smooth scrolling."
    mentions = find_skill_mentions(text, ["gsap", "lenis", "react"])
    ids = [m["skill_id"] for m in mentions]
    assert "gsap" in ids
    assert "lenis" in ids
    assert "react" not in ids


def test_find_skill_mentions_word_boundary():
    """Test that skill mentions respect word boundaries."""
    text = "The graphql library is different from graphql-core."
    mentions = find_skill_mentions(text, ["graphql"])
    assert len(mentions) == 1


def test_detect_relationship_type_depends_on():
    """Test dependency detection."""
    context = "This skill requires gsap to function properly."
    rel_type = detect_relationship_type(context, "gsap")
    assert rel_type == "depends-on"


def test_detect_relationship_type_references():
    """Test reference detection."""
    context = "See also lenis for smooth scroll integration."
    rel_type = detect_relationship_type(context, "lenis")
    assert rel_type == "references"


def test_build_links_structure():
    """Test that build_links returns the expected structure."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create actual skill folders with SKILL.md files
        for skill_id, desc in [("skill-a", "Uses skill-b"), ("skill-b", "Standalone")]:
            skill_dir = Path(tmpdir) / skill_id
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                f"---\nname: {skill_id}\ndescription: {desc}\nallowed-tools: []\n---\n\nBody."
            )

        skills = [
            {"id": "skill-a", "name": "Skill A", "description": "Uses skill-b", "folder": "skill-a"},
            {"id": "skill-b", "name": "Skill B", "description": "Standalone skill", "folder": "skill-b"},
        ]
        link_data = build_links(skills, str(tmpdir))
        assert "total_links" in link_data
        assert "skills_with_links" in link_data
        assert "links" in link_data


def test_build_links_bidirectional():
    """Test that links are bidirectional."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Put references in body text (linker reads body, not frontmatter)
        (Path(tmpdir) / "skill-a").mkdir()
        (Path(tmpdir) / "skill-a" / "SKILL.md").write_text(
            "---\nname: skill-a\ndescription: Skill A\nallowed-tools: []\n---\n\nThis skill uses skill-b for smooth operation."
        )
        (Path(tmpdir) / "skill-b").mkdir()
        (Path(tmpdir) / "skill-b" / "SKILL.md").write_text(
            "---\nname: skill-b\ndescription: Skill B\nallowed-tools: []\n---\n\nStandalone skill."
        )

        skills = [
            {"id": "skill-a", "name": "Skill A", "description": "Uses skill-b", "folder": "skill-a"},
            {"id": "skill-b", "name": "Skill B", "description": "Standalone", "folder": "skill-b"},
        ]
        link_data = build_links(skills, str(tmpdir))
        link_ids = {(l["from"], l["to"]) for l in link_data["links"]}
        assert ("skill-a", "skill-b") in link_ids
        assert ("skill-b", "skill-a") in link_ids


if __name__ == "__main__":
    test_find_skill_mentions()
    test_find_skill_mentions_word_boundary()
    test_detect_relationship_type_depends_on()
    test_detect_relationship_type_references()
    test_build_links_structure()
    test_build_links_bidirectional()
    print("All linker tests passed.")