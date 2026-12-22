#!/usr/bin/env python3
"""
Phase 6: Heuristic Learning & Anti-Fixation
Learning layer for the Skill Vault orchestrator.

Builds on Phase 5 session data to:
- Track skill pairing success matrix
- Detect optimal chain patterns
- Model user preferences (categories, styles)
- Detect anti-patterns (failing combinations)
- Re-rank skill selections using historical success
- Prevent fixation via epsilon-greedy exploration

Usage:
    python phase6_learning.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command build-matrix
    python phase6_learning.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command chains --limit 10
    python phase6_learning.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command preferences
    python phase6_learning.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command anti-patterns
    python phase6_learning.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command recommend --task "Build a premium landing page" --skills clean,awwwards-animations,gsap
    python phase6_learning.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command explore --skills clean,awwwards-animations,gsap --epsilon 0.3
"""

import os
import re
import json
import sys
import argparse
import itertools
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict


# ---------------------------------------------------------------------------
# Learning engine
# ---------------------------------------------------------------------------

class LearningEngine:
    """
    Heuristic learning engine that analyzes session history to improve
    skill selection and prevent fixation on suboptimal chains.
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.sessions_path = self.workspace_path / "sessions"
        self.stats_path = self.sessions_path / "skill-stats.json"
        self.learning_path = self.workspace_path / "learning.json"
        self._ensure_structure()

    def _ensure_structure(self):
        """Create learning output file if it doesn't exist."""
        self.sessions_path.mkdir(parents=True, exist_ok=True)
        if not self.learning_path.exists():
            self._write_json(self.learning_path, {
                "schema_version": "1.0",
                "pairing_matrix": {},
                "chain_patterns": [],
                "preferences": {},
                "anti_patterns": [],
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })

    def _write_json(self, path: Path, data: dict):
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp_path.replace(path)

    def _read_json(self, path: Path, default=None):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return default

    # ------------------------------------------------------------------
    # Data collection from sessions
    # ------------------------------------------------------------------

    def _load_sessions(self) -> list:
        """Load all session records from the sessions folder."""
        sessions = []
        if not self.sessions_path.exists():
            return sessions
        for session_dir in sorted(self.sessions_path.iterdir()):
            if not session_dir.is_dir():
                continue
            run_json = session_dir / "run.json"
            if not run_json.exists():
                continue
            try:
                with open(run_json, "r", encoding="utf-8") as f:
                    run_data = json.load(f)
                feedback_path = session_dir / "feedback.json"
                feedback = {}
                if feedback_path.exists():
                    with open(feedback_path, "r", encoding="utf-8") as f:
                        feedback = json.load(f)
                outputs_path = session_dir / "outputs.json"
                outputs = {}
                if outputs_path.exists():
                    with open(outputs_path, "r", encoding="utf-8") as f:
                        outputs = json.load(f)
                sessions.append({
                    "run_id": run_data.get("run_id", session_dir.name),
                    "task": run_data.get("task", ""),
                    "status": run_data.get("status", "unknown"),
                    "selected_skills": run_data.get("selected_skills", []),
                    "skill_states": run_data.get("skill_states", {}),
                    "feedback": feedback,
                    "outputs": outputs,
                })
            except (json.JSONDecodeError, OSError):
                continue
        return sessions

    def _load_skill_stats(self) -> dict:
        """Load per-skill usage statistics."""
        return self._read_json(self.stats_path, {"skills": {}})

    # ------------------------------------------------------------------
    # Pairing matrix
    # ------------------------------------------------------------------

    def build_pairing_matrix(self) -> dict:
        """
        Analyze all sessions to build a skill-pairing success matrix.
        For each pair of skills that co-occurred in a session, track:
        - How often they appeared together
        - How often the session succeeded (both completed)
        - Average user rating when both were used
        """
        sessions = self._load_sessions()
        pair_data = defaultdict(lambda: {
            "co_occurrences": 0,
            "joint_successes": 0,
            "joint_failures": 0,
            "ratings": [],
            "session_count": 0,
        })

        for session in sessions:
            skills = session.get("selected_skills", [])
            skill_states = session.get("skill_states", {})
            rating = session.get("feedback", {}).get("rating")

            # Determine session success
            completed = [
                sid for sid, info in skill_states.items()
                if info.get("state") == "completed"
            ]
            failed = [
                sid for sid, info in skill_states.items()
                if info.get("state") == "failed"
            ]
            session_success = len(completed) > 0 and len(failed) == 0

            # Generate all pairs from selected skills
            for skill_a, skill_b in itertools.combinations(skills, 2):
                pair_key = tuple(sorted([skill_a, skill_b]))
                pd = pair_data[pair_key]
                pd["co_occurrences"] += 1
                pd["session_count"] += 1

                if skill_a in completed and skill_b in completed:
                    pd["joint_successes"] += 1
                elif skill_a in failed or skill_b in failed:
                    pd["joint_failures"] += 1

                if rating is not None:
                    pd["ratings"].append(rating)

        # Convert to output format with computed metrics
        matrix = {}
        for pair_key, pd in pair_data.items():
            skill_a, skill_b = pair_key
            joint_total = pd["joint_successes"] + pd["joint_failures"]
            success_rate = (
                pd["joint_successes"] / joint_total if joint_total > 0 else 0.0
            )
            avg_rating = (
                sum(pd["ratings"]) / len(pd["ratings"]) if pd["ratings"] else 0.0
            )

            matrix[f"{skill_a}___{skill_b}"] = {
                "skill_a": skill_a,
                "skill_b": skill_b,
                "co_occurrences": pd["co_occurrences"],
                "joint_successes": pd["joint_successes"],
                "joint_failures": pd["joint_failures"],
                "joint_success_rate": round(success_rate, 3),
                "avg_rating": round(avg_rating, 2),
                "strength": round(
                    success_rate * 0.6 + (avg_rating / 5.0) * 0.4, 3
                ),
            }

        # Sort by strength descending
        sorted_matrix = dict(
            sorted(matrix.items(), key=lambda x: x[1]["strength"], reverse=True)
        )

        # Save to learning file
        learning = self._read_json(self.learning_path, {})
        learning["pairing_matrix"] = sorted_matrix
        learning["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(self.learning_path, learning)

        return sorted_matrix

    def get_pair_strength(self, skill_a: str, skill_b: str) -> float:
        """Get the strength score (0-1) for a skill pair."""
        learning = self._read_json(self.learning_path, {})
        matrix = learning.get("pairing_matrix", {})
        key = f"{min(skill_a, skill_b)}___{max(skill_a, skill_b)}"
        return matrix.get(key, {}).get("strength", 0.0)

    # ------------------------------------------------------------------
    # Chain patterns
    # ------------------------------------------------------------------

    def detect_chain_patterns(self, min_occurrences: int = 2) -> list:
        """
        Detect frequently occurring skill sequences (chains) across sessions.
        Only considers sessions where all skills completed successfully.
        """
        sessions = self._load_sessions()
        pattern_counter = Counter()

        for session in sessions:
            skill_states = session.get("skill_states", {})
            # Only successful sessions
            failed = [
                sid for sid, info in skill_states.items()
                if info.get("state") == "failed"
            ]
            if failed:
                continue

            # Get completed skills in order (based on selected_skills order)
            selected = session.get("selected_skills", [])
            completed_in_order = [
                sid for sid in selected
                if skill_states.get(sid, {}).get("state") == "completed"
            ]

            if len(completed_in_order) < 2:
                continue

            # Record the full chain and all sub-chains of length 2+
            for length in range(2, len(completed_in_order) + 1):
                for i in range(len(completed_in_order) - length + 1):
                    sub_chain = tuple(completed_in_order[i:i + length])
                    pattern_counter[sub_chain] += 1

        # Filter by minimum occurrences
        patterns = [
            {
                "chain": list(chain),
                "length": len(chain),
                "occurrences": count,
                "confidence": min(1.0, count / 10.0),  # Cap confidence at 1.0
            }
            for chain, count in pattern_counter.items()
            if count >= min_occurrences
        ]

        # Sort by occurrences descending, then by length
        patterns.sort(key=lambda p: (-p["occurrences"], -p["length"]))

        # Save to learning file
        learning = self._read_json(self.learning_path, {})
        learning["chain_patterns"] = patterns
        learning["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(self.learning_path, learning)

        return patterns

    # ------------------------------------------------------------------
    # User preferences
    # ------------------------------------------------------------------

    def model_preferences(self) -> dict:
        """
        Model user preferences from session feedback and ratings.
        Tracks:
        - Preferred categories (weighted by rating)
        - Preferred styles (from skill tags + ratings)
        - Preferred output types
        - Disliked categories/skills (low ratings)
        """
        sessions = self._load_sessions()
        skill_stats = self._load_skill_stats()

        category_scores = defaultdict(lambda: {"total": 0, "sum": 0, "count": 0})
        tag_scores = defaultdict(lambda: {"total": 0, "sum": 0, "count": 0})
        skill_ratings = defaultdict(list)

        for session in sessions:
            rating = session.get("feedback", {}).get("rating")
            if rating is None:
                continue

            skill_states = session.get("skill_states", {})
            for skill_id, state_info in skill_states.items():
                skill_def = state_info.get("skill_def", {})
                category = skill_def.get("category", "General")
                tags = skill_def.get("tags", [])

                # Category scoring
                cat = category_scores[category]
                cat["total"] += rating
                cat["sum"] += 1
                cat["count"] += 1

                # Tag scoring
                for tag in tags:
                    t = tag_scores[tag]
                    t["total"] += rating
                    t["sum"] += 1
                    t["count"] += 1

                # Skill-level ratings
                skill_ratings[skill_id].append(rating)

        # Compute category preferences
        category_prefs = {}
        for cat, data in category_scores.items():
            if data["count"] > 0:
                category_prefs[cat] = {
                    "avg_rating": round(data["total"] / data["count"], 2),
                    "sessions": data["count"],
                    "weight": round((data["total"] / data["count"]) / 5.0, 3),
                }

        # Compute tag preferences
        tag_prefs = {}
        for tag, data in tag_scores.items():
            if data["count"] > 0:
                tag_prefs[tag] = {
                    "avg_rating": round(data["total"] / data["count"], 2),
                    "sessions": data["count"],
                    "weight": round((data["total"] / data["count"]) / 5.0, 3),
                }

        # Compute skill preferences
        skill_prefs = {}
        for skill_id, ratings in skill_ratings.items():
            skill_prefs[skill_id] = {
                "avg_rating": round(sum(ratings) / len(ratings), 2),
                "sessions": len(ratings),
            }

        preferences = {
            "categories": dict(
                sorted(category_prefs.items(), key=lambda x: -x[1]["weight"])
            ),
            "tags": dict(
                sorted(tag_prefs.items(), key=lambda x: -x[1]["weight"])
            ),
            "skills": dict(
                sorted(skill_prefs.items(), key=lambda x: -x[1]["avg_rating"])
            ),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        # Save to learning file
        learning = self._read_json(self.learning_path, {})
        learning["preferences"] = preferences
        learning["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(self.learning_path, learning)

        return preferences

    def get_category_weight(self, category: str) -> float:
        """Get the user preference weight (0-1) for a category."""
        learning = self._read_json(self.learning_path, {})
        prefs = learning.get("preferences", {})
        cats = prefs.get("categories", {})
        return cats.get(category, {}).get("weight", 0.5)

    def get_tag_weight(self, tag: str) -> float:
        """Get the user preference weight (0-1) for a tag."""
        learning = self._read_json(self.learning_path, {})
        prefs = learning.get("preferences", {})
        tags = prefs.get("tags", {})
        return tags.get(tag, {}).get("weight", 0.5)

    # ------------------------------------------------------------------
    # Anti-patterns
    # ------------------------------------------------------------------

    def detect_anti_patterns(
        self, min_co_occurrences: int = 2, max_success_rate: float = 0.3
    ) -> list:
        """
        Detect skill pairs that frequently co-occur but have low success rates.
        These are anti-patterns — combinations that tend to fail together.
        """
        learning = self._read_json(self.learning_path, {})
        matrix = learning.get("pairing_matrix", {})

        anti_patterns = []
        for key, pair in matrix.items():
            if (
                pair["co_occurrences"] >= min_co_occurrences
                and pair["joint_success_rate"] <= max_success_rate
                and pair["joint_failures"] > 0
            ):
                anti_patterns.append({
                    "skill_a": pair["skill_a"],
                    "skill_b": pair["skill_b"],
                    "co_occurrences": pair["co_occurrences"],
                    "joint_success_rate": pair["joint_success_rate"],
                    "joint_failures": pair["joint_failures"],
                    "avg_rating": pair["avg_rating"],
                    "severity": round(
                        pair["joint_failures"] / pair["co_occurrences"], 3
                    ),
                })

        anti_patterns.sort(key=lambda p: -p["severity"])

        learning = self._read_json(self.learning_path, {})
        learning["anti_patterns"] = anti_patterns
        learning["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(self.learning_path, learning)

        return anti_patterns

    def is_anti_pattern(self, skill_a: str, skill_b: str) -> bool:
        """Check if a skill pair is a known anti-pattern."""
        learning = self._read_json(self.learning_path, {})
        patterns = learning.get("anti_patterns", [])
        for p in patterns:
            if {p["skill_a"], p["skill_b"]} == {skill_a, skill_b}:
                return True
        return False

    # ------------------------------------------------------------------
    # Smart recommendation (re-rank Phase 3 selection)
    # ------------------------------------------------------------------

    def re_rank_skills(
        self, skills: list, answers: dict, epsilon: float = 0.2
    ) -> list:
        """
        Re-rank a list of candidate skills using historical data plus
        epsilon-greedy exploration to prevent fixation.

        Args:
            skills: List of skill dicts from Phase 3 selection
            answers: User interview answers (domain, output, style, etc.)
            epsilon: Exploration rate (0.0 = pure exploitation, 1.0 = random)

        Returns:
            Re-ranked list of skills with learning metadata added
        """
        learning = self._read_json(self.learning_path, {})
        matrix = learning.get("pairing_matrix", {})
        prefs = learning.get("preferences", {})
        anti_patterns = learning.get("anti_patterns", [])

        # Build anti-pattern lookup set
        anti_set = set()
        for p in anti_patterns:
            anti_set.add(frozenset([p["skill_a"], p["skill_b"]]))

        user_style = answers.get("style", "").lower()
        user_domain = answers.get("domain", "").lower()
        all_user_text = f"{user_domain} {user_style}"

        scored = []
        for skill in skills:
            skill_id = skill["id"]
            skill_name = skill.get("name", skill_id)
            skill_category = skill.get("category", "General")
            skill_tags = skill.get("tags", [])
            base_score = skill.get("_selection_score", 0.0)

            # --- Historical success bonus ---
            pair_bonus = 0.0
            pair_count = 0
            for other in skills:
                other_id = other["id"]
                if other_id == skill_id:
                    continue
                pair_strength = self.get_pair_strength(skill_id, other_id)
                if pair_strength > 0:
                    pair_bonus += pair_strength
                    pair_count += 1
            if pair_count > 0:
                pair_bonus /= pair_count

            # --- Preference weight (category + tags) ---
            cat_weight = self.get_category_weight(skill_category)
            tag_weights = [self.get_tag_weight(t) for t in skill_tags]
            avg_tag_weight = sum(tag_weights) / len(tag_weights) if tag_weights else 0.5

            # --- Anti-pattern penalty ---
            anti_penalty = 0.0
            for other in skills:
                other_id = other["id"]
                if other_id == skill_id:
                    continue
                if frozenset([skill_id, other_id]) in anti_set:
                    anti_penalty += 0.15

            # --- Novelty boost (skills with few uses get a small boost) ---
            skill_stats = self._load_skill_stats()
            stat = skill_stats.get("skills", {}).get(skill_id, {})
            total_uses = stat.get("total_uses", 0)
            novelty_boost = max(0.0, 0.1 - (total_uses * 0.01))  # Decays with use

            # Compute final score
            final_score = (
                base_score * 0.40
                + pair_bonus * 0.25
                + cat_weight * 0.15
                + avg_tag_weight * 0.10
                + novelty_boost * 0.05
                - anti_penalty
            )
            final_score = max(0.0, min(1.0, final_score))

            scored.append({
                **skill,
                "skill_name": skill.get("name", skill_id),
                "_base_score": base_score,
                "_pair_bonus": round(pair_bonus, 3),
                "_cat_weight": round(cat_weight, 3),
                "_tag_weight": round(avg_tag_weight, 3),
                "_anti_penalty": round(anti_penalty, 3),
                "_novelty_boost": round(novelty_boost, 3),
                "_final_score": round(final_score, 3),
                "_learning_applied": True,
            })

        # Sort by final score descending
        scored.sort(key=lambda x: x["_final_score"], reverse=True)

        # --- Epsilon-greedy exploration ---
        if epsilon > 0.0 and len(scored) > 1:
            import random
            # With probability epsilon, swap a lower-ranked skill upward
            # to encourage exploration of underused skills
            if random.random() < epsilon:
                # Pick a random skill from the bottom half and move it up
                mid = len(scored) // 2
                if mid > 0:
                    explore_idx = random.randint(mid, len(scored) - 1)
                    explore_skill = scored.pop(explore_idx)
                    scored.insert(0, explore_skill)
                    explore_skill["_exploration_swap"] = True

        return scored

    def suggest_alternatives(
        self, skill_id: str, skills_pool: list, limit: int = 5
    ) -> list:
        """
        Suggest alternative skills that could replace a given skill,
        based on similar categories/tags and high pairing strength.
        """
        skill_def = None
        for s in skills_pool:
            if s["id"] == skill_id:
                skill_def = s
                break

        if not skill_def:
            return []

        skill_category = skill_def.get("category", "")
        skill_tags = set(skill_def.get("tags", []))

        scored = []
        for candidate in skills_pool:
            if candidate["id"] == skill_id:
                continue

            cand_category = candidate.get("category", "")
            cand_tags = set(candidate.get("tags", []))

            # Category match bonus
            cat_bonus = 0.3 if cand_category == skill_category else 0.0

            # Tag overlap bonus
            tag_overlap = len(skill_tags & cand_tags)
            tag_bonus = min(0.3, tag_overlap * 0.1)

            # Pairing strength (if they've been used together)
            pair_strength = self.get_pair_strength(skill_id, candidate["id"])

            # Not an anti-pattern
            if self.is_anti_pattern(skill_id, candidate["id"]):
                continue

            total = cat_bonus + tag_bonus + pair_strength * 0.4
            scored.append({
                "skill_id": candidate["id"],
                "skill_name": candidate.get("name", candidate["id"]),
                "category": cand_category,
                "score": round(total, 3),
                "reason": (
                    f"Same category ({skill_category})" if cat_bonus > 0 else ""
                )
                + (
                    f" | shared tags: {', '.join(skill_tags & cand_tags)}"
                    if tag_overlap > 0
                    else ""
                )
                + (
                    f" | pairs well (strength: {pair_strength})"
                    if pair_strength > 0
                    else ""
                ),
            })

        scored.sort(key=lambda x: -x["score"])
        return scored[:limit]

    # ------------------------------------------------------------------
    # Full analysis
    # ------------------------------------------------------------------

    def run_full_analysis(self) -> dict:
        """Run all learning analyses and return combined results."""
        matrix = self.build_pairing_matrix()
        patterns = self.detect_chain_patterns()
        preferences = self.model_preferences()
        anti_patterns = self.detect_anti_patterns()

        return {
            "pairing_matrix": matrix,
            "chain_patterns": patterns,
            "preferences": preferences,
            "anti_patterns": anti_patterns,
            "summary": {
                "total_pairs": len(matrix),
                "strong_pairs": sum(
                    1 for p in matrix.values() if p["strength"] > 0.7
                ),
                "weak_pairs": sum(
                    1 for p in matrix.values() if p["strength"] < 0.3
                ),
                "total_patterns": len(patterns),
                "total_anti_patterns": len(anti_patterns),
                "top_categories": list(preferences.get("categories", {}).keys())[:5],
                "top_tags": list(preferences.get("tags", {}).keys())[:5],
            },
        }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Phase 6 Heuristic Learning & Anti-Fixation for Skill Vault"
    )
    parser.add_argument(
        "--workspace",
        default=r"C:\Users\Tharoon\vault-workspace",
        help="Vault workspace directory",
    )
    parser.add_argument(
        "--command",
        choices=[
            "build-matrix",
            "chains",
            "preferences",
            "anti-patterns",
            "recommend",
            "explore",
            "analyze",
            "alternatives",
        ],
        default="analyze",
        help="Command to execute",
    )
    parser.add_argument(
        "--task",
        default=None,
        help="Task description for recommendation commands",
    )
    parser.add_argument(
        "--skills",
        default=None,
        help="Comma-separated skill IDs for recommend/explore/alternatives",
    )
    parser.add_argument(
        "--skill-id",
        default=None,
        help="Target skill ID for alternatives command",
    )
    parser.add_argument(
        "--epsilon",
        type=float,
        default=0.2,
        help="Exploration rate for explore command (0.0-1.0)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Limit for chain/alternatives output",
    )
    parser.add_argument(
        "--min-co-occurrences",
        type=int,
        default=2,
        help="Minimum co-occurrences for anti-pattern detection",
    )
    parser.add_argument(
        "--max-success-rate",
        type=float,
        default=0.3,
        help="Max success rate for anti-pattern classification",
    )
    args = parser.parse_args()

    workspace_path = args.workspace
    engine = LearningEngine(workspace_path)

    if args.command == "build-matrix":
        matrix = engine.build_pairing_matrix()
        print(f"\n{'=' * 60}")
        print(f"SKILL PAIRING MATRIX ({len(matrix)} pairs)")
        print(f"{'=' * 60}")
        count = 0
        for key, pair in matrix.items():
            if count >= args.limit:
                break
            print(
                f"  {pair['skill_a']:25} + {pair['skill_b']:25} "
                f"| strength: {pair['strength']:.2f} "
                f"| co-occur: {pair['co_occurrences']} "
                f"| success: {pair['joint_success_rate']:.0%}"
            )
            count += 1
        print()

    elif args.command == "chains":
        patterns = engine.detect_chain_patterns()
        print(f"\n{'=' * 60}")
        print(f"CHAIN PATTERNS ({len(patterns)} found)")
        print(f"{'=' * 60}")
        for p in patterns[: args.limit]:
            chain_str = " -> ".join(p["chain"])
            print(
                f"  {chain_str} | occurrences: {p['occurrences']} "
                f"| confidence: {p['confidence']:.2f}"
            )
        print()

    elif args.command == "preferences":
        prefs = engine.model_preferences()
        print(f"\n{'=' * 60}")
        print(f"USER PREFERENCES")
        print(f"{'=' * 60}")
        print("\nTop Categories:")
        for cat, data in list(prefs.get("categories", {}).items())[: args.limit]:
            print(
                f"  {cat:25} | weight: {data['weight']:.2f} "
                f"| avg rating: {data['avg_rating']} "
                f"| sessions: {data['sessions']}"
            )
        print("\nTop Tags:")
        for tag, data in list(prefs.get("tags", {}).items())[: args.limit]:
            print(
                f"  {tag:25} | weight: {data['weight']:.2f} "
                f"| avg rating: {data['avg_rating']} "
                f"| sessions: {data['sessions']}"
            )
        print()

    elif args.command == "anti-patterns":
        patterns = engine.detect_anti_patterns(
            min_co_occurrences=args.min_co_occurrences,
            max_success_rate=args.max_success_rate,
        )
        print(f"\n{'=' * 60}")
        print(f"ANTI-PATTERNS ({len(patterns)} found)")
        print(f"{'=' * 60}")
        for p in patterns:
            print(
                f"  {p['skill_a']:25} + {p['skill_b']:25} "
                f"| severity: {p['severity']:.2f} "
                f"| co-occur: {p['co_occurrences']} "
                f"| success: {p['joint_success_rate']:.0%} "
                f"| failures: {p['joint_failures']}"
            )
        print()

    elif args.command == "recommend":
        if not args.skills:
            print("ERROR: --skills required for recommend command", file=sys.stderr)
            sys.exit(1)
        skill_ids = [s.strip() for s in args.skills.split(",")]

        # Load skill definitions from index
        index_path = Path(workspace_path).parent / "Downloads" / "skills-index.json"
        if not index_path.exists():
            # Try default location
            index_path = Path(r"C:\Users\Tharoon\Downloads\skills-index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            print("ERROR: Could not load skills index", file=sys.stderr)
            sys.exit(1)

        skills_by_id = {s["id"]: s for s in index_data.get("skills", [])}
        candidates = [skills_by_id[sid] for sid in skill_ids if sid in skills_by_id]

        answers = {
            "domain": "",
            "output": "",
            "style": "",
            "constraints": "",
            "depth": "",
        }
        if args.task:
            task_lower = args.task.lower()
            # Simple keyword detection
            for kw in ["3d", "webgl", "three", "mesh", "material"]:
                if kw in task_lower:
                    answers["domain"] = "3D & Materials"
                    break
            for kw in ["animate", "gsap", "scroll", "motion"]:
                if kw in task_lower:
                    answers["domain"] = "Animation"
                    break
            for kw in ["premium", "luxury", "polished"]:
                if kw in task_lower:
                    answers["style"] = "premium"
                    break
            for kw in ["minimal", "clean"]:
                if kw in task_lower:
                    answers["style"] = "minimal"
                    break

        re_ranked = engine.re_rank_skills(candidates, answers, epsilon=0.0)
        print(f"\n{'=' * 60}")
        print(f"SMART RECOMMENDATION (re-ranked by learning)")
        print(f"{'=' * 60}")
        print(f"Task: {args.task or '(none provided)'}")
        print()
        for i, skill in enumerate(re_ranked, 1):
            line = (
                f"#{i} {skill['skill_name']:30} "
                f"final: {skill['_final_score']:.2f} "
                f"base: {skill['_base_score']:.2f} "
                f"pair: {skill['_pair_bonus']:.2f} "
                f"cat: {skill['_cat_weight']:.2f}"
            )
            print(line)
            if skill.get("_anti_penalty", 0) > 0:
                print(f"       anti-pattern penalty: {skill['_anti_penalty']:.2f}")
        print()

    elif args.command == "explore":
        if not args.skills:
            print("ERROR: --skills required for explore command", file=sys.stderr)
            sys.exit(1)
        skill_ids = [s.strip() for s in args.skills.split(",")]

        index_path = Path(workspace_path).parent / "Downloads" / "skills-index.json"
        if not index_path.exists():
            index_path = Path(r"C:\Users\Tharoon\Downloads\skills-index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            print("ERROR: Could not load skills index", file=sys.stderr)
            sys.exit(1)

        skills_by_id = {s["id"]: s for s in index_data.get("skills", [])}
        candidates = [skills_by_id[sid] for sid in skill_ids if sid in skills_by_id]

        answers = {"domain": "", "output": "", "style": "", "constraints": "", "depth": ""}
        re_ranked = engine.re_rank_skills(candidates, answers, epsilon=args.epsilon)
        print(f"\n{'=' * 60}")
        print(f"EXPLORATION (epsilon={args.epsilon})")
        print(f"{'=' * 60}")
        for i, skill in enumerate(re_ranked, 1):
            marker = " [EXPLORE]" if skill.get("_exploration_swap") else ""
            print(
                f"#{i} {skill['skill_name']:30} "
                f"score: {skill['_final_score']:.2f}{marker}"
            )
        print()

    elif args.command == "alternatives":
        if not args.skill_id:
            print("ERROR: --skill-id required for alternatives command", file=sys.stderr)
            sys.exit(1)

        index_path = Path(workspace_path).parent / "Downloads" / "skills-index.json"
        if not index_path.exists():
            index_path = Path(r"C:\Users\Tharoon\Downloads\skills-index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            print("ERROR: Could not load skills index", file=sys.stderr)
            sys.exit(1)

        all_skills = index_data.get("skills", [])
        alts = engine.suggest_alternatives(args.skill_id, all_skills, limit=args.limit)
        print(f"\n{'=' * 60}")
        print(f"ALTERNATIVES FOR: {args.skill_id}")
        print(f"{'=' * 60}")
        for a in alts:
            print(f"  {a['skill_id']:30} | score: {a['score']:.2f} | {a['reason']}")
        print()

    elif args.command == "analyze":
        results = engine.run_full_analysis()
        print(f"\n{'=' * 60}")
        print(f"FULL LEARNING ANALYSIS")
        print(f"{'=' * 60}")
        s = results["summary"]
        print(f"Total pairs tracked: {s['total_pairs']}")
        print(f"Strong pairs (>0.7): {s['strong_pairs']}")
        print(f"Weak pairs (<0.3): {s['weak_pairs']}")
        print(f"Chain patterns: {s['total_patterns']}")
        print(f"Anti-patterns: {s['total_anti_patterns']}")
        print(f"Top categories: {', '.join(s['top_categories'])}")
        print(f"Top tags: {', '.join(s['top_tags'])}")
        print()

    print(f"\n[Phase 6] Heuristic Learning & Anti-Fixation command complete.")


if __name__ == "__main__":
    main()
