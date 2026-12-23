"""Tests for the skill selector (Phase 3)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vault.selector import score_skill, resolve_dependencies, select_chain


def make_skill(skill_id, name, description, category, tags=None, allowed_tools=None):
    """Helper to create a skill dict."""
    return {
        "id": skill_id,
        "name": name,
        "description": description,
        "category": category,
        "folder": skill_id,
        "path": f"/skills/{skill_id}",
        "allowed_tools": allowed_tools or [],
        "inputs": [],
        "outputs": [],
        "listens_to": [],
        "emits": [],
        "tags": tags or [],
    }


def test_score_skill_matches_category():
    """Test that skills matching the user's domain score higher."""
    skill = make_skill(
        "awwwards-animations",
        "Awwwards Animations",
        "Premium React animation skill using GSAP and Lenis",
        "Animation",
        tags=["gsap", "lenis", "react"],
    )
    answers = {
        "domain": "Animation",
        "output": "html",
        "style": "premium",
        "constraints": "",
        "depth": "",
    }
    score = score_skill(skill, answers, {"links": []})
    assert 0.0 <= score <= 1.0
    assert score > 0.0  # Should have some match


def test_score_skill_no_match():
    """Test that irrelevant skills score low."""
    skill = make_skill(
        "3d-wood-material",
        "3D Wood Material",
        "Procedural wood shader for Three.js",
        "3D & Materials",
        tags=["threejs", "shader", "wood"],
    )
    answers = {
        "domain": "Animation",
        "output": "html",
        "style": "premium",
        "constraints": "",
        "depth": "",
    }
    score = score_skill(skill, answers, {"links": []})
    assert score < 0.5  # Should be low relevance


def test_resolve_dependencies_linear():
    """Test topological sort respects depends-on relationships."""
    links = {
        "links": [
            {"from": "awwwards-animations", "to": "clean", "type": "depends-on"},
        ]
    }
    order = resolve_dependencies(["clean", "awwwards-animations"], links)
    assert order.index("clean") < order.index("awwwards-animations")


def test_resolve_dependencies_no_cycle():
    """Test that dependency resolution handles no-cycle case."""
    links = {"links": []}
    order = resolve_dependencies(["a", "b", "c"], links)
    assert set(order) == {"a", "b", "c"}
    assert len(order) == 3


def test_select_chain():
    """Test skill chain selection returns sorted skills."""
    skills = [
        make_skill("clean", "Clean", "Minimalist design skill", "Design", tags=["html", "css"]),
        make_skill("awwwards-animations", "Awwwards Animations", "Premium animations", "Animation", tags=["gsap", "lenis"]),
        make_skill("gsap", "GSAP", "Animation library", "Animation", tags=["gsap", "javascript"]),
    ]
    links = {"links": []}
    answers = {
        "domain": "Animation",
        "output": "html",
        "style": "premium",
        "constraints": "",
        "depth": "",
    }
    selected = select_chain(skills, links, answers, max_skills=10)
    assert len(selected) <= 3
    assert all("_selection_score" in s for s in selected)
    # Scores should be sorted descending
    scores = [s["_selection_score"] for s in selected]
    assert scores == sorted(scores, reverse=True)


if __name__ == "__main__":
    test_score_skill_matches_category()
    test_score_skill_no_match()
    test_resolve_dependencies_linear()
    test_resolve_dependencies_no_cycle()
    test_select_chain()
    print("All selector tests passed.")