#!/usr/bin/env python3
"""
Phase 5: Session Context & Memory
Session store, context portability, skill usage history, feedback loop,
and cross-session resume for the Skill Vault orchestrator.

Usage:
    python phase5_memory.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command list
    python phase5_memory.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command export --run-id run-20261222-061628 --output session-backup.json
    python phase5_memory.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command feedback --run-id run-20261222-061628 --rating 5 --note "Great results"
    python phase5_memory.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command stats --skill-id awwwards-animations
    python phase5_memory.py --workspace "C:\\Users\\Tharoon\\vault-workspace" --command resume --run-id run-20261222-061628
"""

import os
import re
import json
import sys
import argparse
import shutil
import uuid
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict


# ---------------------------------------------------------------------------
# Session store
# ---------------------------------------------------------------------------

class SessionStore:
    """
    Manages session persistence for the Skill Vault.
    Structure:
      vault-workspace/
        sessions/
          index.json              - Master index of all sessions
          <run-id>/
            run.json              - Full run data (copy from orchestrator)
            feedback.json         - User feedback (rating, note, timestamp)
            context-snapshot.json - Context state at session end
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.sessions_path = self.workspace_path / "sessions"
        self.index_path = self.sessions_path / "index.json"
        self._ensure_structure()

    def _ensure_structure(self):
        """Create sessions directory and index if they don't exist."""
        self.sessions_path.mkdir(parents=True, exist_ok=True)

        if not self.index_path.exists():
            self._write_json(self.index_path, {
                "schema_version": "1.0",
                "sessions": [],
                "created_at": datetime.now(timezone.utc).isoformat(),
            })

    def _write_json(self, path: Path, data: dict):
        """Write JSON data to a file atomically."""
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp_path.replace(path)

    def _read_json(self, path: Path, default=None):
        """Read JSON data from a file."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return default

    def _read_index(self) -> dict:
        """Read the sessions index."""
        return self._read_json(self.index_path, {
            "schema_version": "1.0",
            "sessions": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    def _write_index(self, data: dict):
        """Write the sessions index."""
        self._write_json(self.index_path, data)

    def record_session(self, run_id: str, task: str, selected_skills: list,
                       run_dir: Path, status: str = "running") -> dict:
        """
        Record a new session in the store. Creates a session folder
        with run data, feedback placeholder, and context snapshot.
        """
        session_dir = self.sessions_path / run_id
        session_dir.mkdir(parents=True, exist_ok=True)

        # Copy run.json from orchestrator workspace
        run_json_src = run_dir / "run.json"
        run_json_dst = session_dir / "run.json"
        if run_json_src.exists():
            shutil.copy2(run_json_src, run_json_dst)

        # Copy outputs.json
        outputs_src = run_dir / "outputs.json"
        outputs_dst = session_dir / "outputs.json"
        if outputs_src.exists():
            shutil.copy2(outputs_src, outputs_dst)

        # Create feedback placeholder
        feedback_path = session_dir / "feedback.json"
        if not feedback_path.exists():
            self._write_json(feedback_path, {
                "run_id": run_id,
                "rating": None,
                "note": "",
                "created_at": None,
                "updated_at": None,
            })

        # Create context snapshot
        context_path = session_dir / "context-snapshot.json"
        context = {
            "run_id": run_id,
            "snapshot_at": datetime.now(timezone.utc).isoformat(),
            "context": {},
        }
        self._write_json(context_path, context)

        # Update index
        index = self._read_index()
        session_entry = {
            "run_id": run_id,
            "task": task,
            "status": status,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "selected_skills": selected_skills,
            "skill_count": len(selected_skills),
            "has_feedback": False,
        }

        # Remove existing entry if re-recording
        index["sessions"] = [
            s for s in index["sessions"] if s["run_id"] != run_id
        ]
        index["sessions"].append(session_entry)
        index["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_index(index)

        return session_entry

    def update_session_status(self, run_id: str, status: str,
                              outputs: dict = None):
        """Update session status and optionally outputs."""
        session_dir = self.sessions_path / run_id
        if not session_dir.exists():
            return False

        # Update run.json
        run_path = session_dir / "run.json"
        run_data = self._read_json(run_path, {})
        run_data["status"] = status
        run_data["updated_at"] = datetime.now(timezone.utc).isoformat()
        if outputs:
            run_data["final_outputs"] = outputs
        self._write_json(run_path, run_data)

        # Copy outputs.json if provided
        if outputs:
            outputs_path = session_dir / "outputs.json"
            self._write_json(outputs_path, outputs)

        # Update index
        index = self._read_index()
        for entry in index["sessions"]:
            if entry["run_id"] == run_id:
                entry["status"] = status
                entry["updated_at"] = datetime.now(timezone.utc).isoformat()
                break
        index["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_index(index)

        return True

    def save_feedback(self, run_id: str, rating: int, note: str = "") -> bool:
        """Save user feedback (rating and note) for a session."""
        session_dir = self.sessions_path / run_id
        if not session_dir.exists():
            return False

        feedback_path = session_dir / "feedback.json"
        feedback = {
            "run_id": run_id,
            "rating": rating,
            "note": note,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self._write_json(feedback_path, feedback)

        # Update index to mark feedback
        index = self._read_index()
        for entry in index["sessions"]:
            if entry["run_id"] == run_id:
                entry["has_feedback"] = True
                entry["rating"] = rating
                break
        index["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_index(index)

        return True

    def save_context_snapshot(self, run_id: str, context: dict) -> bool:
        """Save a context snapshot for a session (for cross-session resume)."""
        session_dir = self.sessions_path / run_id
        if not session_dir.exists():
            return False

        context_path = session_dir / "context-snapshot.json"
        snapshot = {
            "run_id": run_id,
            "snapshot_at": datetime.now(timezone.utc).isoformat(),
            "context": context,
        }
        self._write_json(context_path, snapshot)
        return True

    def list_sessions(self, status_filter: str = None,
                      sort_by: str = "created_at", reverse: bool = True) -> list:
        """List all sessions, optionally filtered by status."""
        index = self._read_index()
        sessions = index.get("sessions", [])

        if status_filter:
            sessions = [s for s in sessions if s.get("status") == status_filter]

        # Sort
        try:
            sessions.sort(
                key=lambda s: s.get(sort_by, ""),
                reverse=reverse,
            )
        except Exception:
            pass

        return sessions

    def get_session(self, run_id: str) -> dict:
        """Get full session data including run data, feedback, and context."""
        session_dir = self.sessions_path / run_id
        if not session_dir.exists():
            return None

        run_data = self._read_json(session_dir / "run.json", {})
        feedback = self._read_json(session_dir / "feedback.json", {})
        context = self._read_json(session_dir / "context-snapshot.json", {})
        outputs = self._read_json(session_dir / "outputs.json", {})

        return {
            "run_id": run_id,
            "run_data": run_data,
            "feedback": feedback,
            "context": context,
            "outputs": outputs,
        }

    def export_session(self, run_id: str, output_path: str) -> bool:
        """Export a session to a portable JSON file."""
        session_data = self.get_session(run_id)
        if not session_data:
            return False

        export_package = {
            "schema_version": "1.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "session": session_data,
        }

        self._write_json(Path(output_path), export_package)
        return True

    def import_session(self, input_path: str, new_run_id: str = None) -> str:
        """Import a session from a portable JSON file. Returns new run_id."""
        try:
            with open(input_path, "r", encoding="utf-8") as f:
                package = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot read import file: {exc}")

        session = package.get("session", {})
        run_data = session.get("run_data", {})
        task = run_data.get("task", "Imported session")
        selected_skills = run_data.get("selected_skills", [])
        new_id = new_run_id or f"imported-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

        # Create a synthetic run directory
        run_dir = self.workspace_path / "runs" / new_id
        run_dir.mkdir(parents=True, exist_ok=True)

        # Save run data
        self._write_json(run_dir / "run.json", run_data)

        # Save outputs
        outputs = session.get("outputs", {})
        if outputs:
            self._write_json(run_dir / "outputs.json", outputs)

        # Save context snapshot
        context = session.get("context", {})
        ctx_data = context.get("context", {})
        if ctx_data:
            self._write_json(run_dir / "context-snapshot.json", {
                "run_id": new_id,
                "snapshot_at": datetime.now(timezone.utc).isoformat(),
                "context": ctx_data,
            })

        # Record in session store
        self.record_session(
            run_id=new_id,
            task=task,
            selected_skills=selected_skills,
            run_dir=run_dir,
            status=run_data.get("status", "imported"),
        )

        # Import feedback if present
        feedback = session.get("feedback", {})
        if feedback.get("rating"):
            self.save_feedback(
                run_id=new_id,
                rating=feedback["rating"],
                note=feedback.get("note", ""),
            )

        return new_id

    def resume_session(self, run_id: str) -> dict:
        """Get data needed to resume a paused/failed session."""
        session = self.get_session(run_id)
        if not session:
            return None

        run_data = session.get("run_data", {})
        skill_states = run_data.get("skill_states", {})
        outputs = session.get("outputs", {})
        context = session.get("context", {}).get("context", {})

        # Find skills that are not completed
        pending = []
        for skill_id, state_info in skill_states.items():
            state = state_info.get("state", "queued")
            if state in ("queued", "running", "failed"):
                pending.append({
                    "skill_id": skill_id,
                    "state": state,
                    "error": state_info.get("error"),
                    "has_output": skill_id in outputs,
                })

        return {
            "run_id": run_id,
            "task": run_data.get("task", ""),
            "status": run_data.get("status", ""),
            "selected_skills": run_data.get("selected_skills", []),
            "completed_skills": [
                sid for sid, info in skill_states.items()
                if info.get("state") == "completed"
            ],
            "pending_skills": pending,
            "existing_outputs": outputs,
            "context": context,
            "feedback": session.get("feedback", {}),
        }


# ---------------------------------------------------------------------------
# Skill usage history
# ---------------------------------------------------------------------------

class SkillUsageTracker:
    """
    Tracks how often each skill is used, success rates, and user ratings.
    Used for the heuristic learning layer (Phase 6).
    """

    def __init__(self, session_store: SessionStore):
        self.session_store = session_store
        self.stats_path = session_store.sessions_path / "skill-stats.json"
        self._ensure_stats()

    def _ensure_stats(self):
        """Create stats file if it doesn't exist."""
        if not self.stats_path.exists():
            self._write_json(self.stats_path, {
                "schema_version": "1.0",
                "skills": {},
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

    def record_skill_use(self, skill_id: str, skill_name: str, category: str,
                         run_id: str, success: bool, rating: int = None):
        """Record that a skill was used in a session."""
        stats = self._read_json(self.stats_path, {
            "schema_version": "1.0",
            "skills": {},
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })

        if skill_id not in stats["skills"]:
            stats["skills"][skill_id] = {
                "skill_id": skill_id,
                "skill_name": skill_name,
                "category": category,
                "total_uses": 0,
                "successful_uses": 0,
                "failed_uses": 0,
                "success_rate": 0.0,
                "ratings": [],
                "average_rating": 0.0,
                "last_used": None,
                "first_used": datetime.now(timezone.utc).isoformat(),
                "runs": [],
            }

        skill_stat = stats["skills"][skill_id]
        skill_stat["total_uses"] += 1
        skill_stat["last_used"] = datetime.now(timezone.utc).isoformat()

        if success:
            skill_stat["successful_uses"] += 1
        else:
            skill_stat["failed_uses"] += 1

        skill_stat["success_rate"] = (
            skill_stat["successful_uses"] / skill_stat["total_uses"]
        )

        if rating is not None:
            skill_stat["ratings"].append({
                "rating": rating,
                "run_id": run_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            # Recompute average
            all_ratings = [r["rating"] for r in skill_stat["ratings"]]
            skill_stat["average_rating"] = sum(all_ratings) / len(all_ratings)

        skill_stat["runs"].append({
            "run_id": run_id,
            "success": success,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # Keep only last 50 runs to prevent unbounded growth
        if len(skill_stat["runs"]) > 50:
            skill_stat["runs"] = skill_stat["runs"][-50:]

        stats["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(self.stats_path, stats)

    def get_skill_stats(self, skill_id: str) -> dict:
        """Get usage statistics for a specific skill."""
        stats = self._read_json(self.stats_path, {"skills": {}})
        return stats["skills"].get(skill_id, None)

    def get_top_skills(self, limit: int = 10, sort_by: str = "total_uses") -> list:
        """Get top skills by usage count or success rate."""
        stats = self._read_json(self.stats_path, {"skills": {}})
        skills = list(stats["skills"].values())

        try:
            skills.sort(key=lambda s: s.get(sort_by, 0), reverse=True)
        except Exception:
            pass

        return skills[:limit]

    def get_skill_success_rates(self) -> list:
        """Get all skills with their success rates, sorted by success rate."""
        stats = self._read_json(self.stats_path, {"skills": {}})
        skills = list(stats["skills"].values())
        skills.sort(key=lambda s: s.get("success_rate", 0), reverse=True)
        return skills

    def record_batch_from_session(self, run_id: str):
        """Process a completed session and update all skill stats."""
        session = self.session_store.get_session(run_id)
        if not session:
            return

        run_data = session.get("run_data", {})
        skill_states = run_data.get("skill_states", {})
        outputs = session.get("outputs", {})
        feedback = session.get("feedback", {})
        rating = feedback.get("rating")

        for skill_id, state_info in skill_states.items():
            state = state_info.get("state", "")
            success = (state == "completed")
            skill_def = state_info.get("skill_def", {})
            skill_name = skill_def.get("name", skill_id)
            category = skill_def.get("category", "General")

            self.record_skill_use(
                skill_id=skill_id,
                skill_name=skill_name,
                category=category,
                run_id=run_id,
                success=success,
                rating=rating,
            )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Phase 5 Session Context & Memory for Skill Vault"
    )
    parser.add_argument(
        "--workspace",
        default=r"C:\Users\Tharoon\vault-workspace",
        help="Vault workspace directory",
    )
    parser.add_argument(
        "--command",
        choices=["list", "show", "export", "import", "feedback", "stats", "resume", "record"],
        default="list",
        help="Command to execute",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Run ID for show/export/feedback/resume commands",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output file path for export command",
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Input file path for import command",
    )
    parser.add_argument(
        "--rating",
        type=int,
        choices=[1, 2, 3, 4, 5],
        default=None,
        help="Rating (1-5) for feedback command",
    )
    parser.add_argument(
        "--note",
        default="",
        help="Note for feedback command",
    )
    parser.add_argument(
        "--skill-id",
        default=None,
        help="Skill ID for stats command",
    )
    parser.add_argument(
        "--status-filter",
        default=None,
        help="Filter sessions by status (running, completed, failed, partial)",
    )
    parser.add_argument(
        "--new-run-id",
        default=None,
        help="New run ID for import command",
    )
    args = parser.parse_args()

    workspace_path = args.workspace
    store = SessionStore(workspace_path)
    tracker = SkillUsageTracker(store)

    if args.command == "list":
        sessions = store.list_sessions(status_filter=args.status_filter)
        print(f"\n{'=' * 60}")
        print(f"SESSIONS ({len(sessions)})")
        print(f"{'=' * 60}")
        for s in sessions:
            feedback_str = ""
            if s.get("has_feedback"):
                feedback_str = f" [rating: {s.get('rating')}]"
            print(f"  {s['run_id']} | {s['status']:12} | {s['skill_count']:2} skills | {s['task'][:50]}{feedback_str}")
        print()

    elif args.command == "show":
        if not args.run_id:
            print("ERROR: --run-id required for show command", file=sys.stderr)
            sys.exit(1)
        session = store.get_session(args.run_id)
        if not session:
            print(f"ERROR: Session not found: {args.run_id}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(session, indent=2, ensure_ascii=False))

    elif args.command == "export":
        if not args.run_id:
            print("ERROR: --run-id required for export command", file=sys.stderr)
            sys.exit(1)
        if not args.output:
            args.output = f"session-{args.run_id}.json"
        success = store.export_session(args.run_id, args.output)
        if success:
            print(f"Session exported to: {args.output}")
        else:
            print(f"ERROR: Could not export session: {args.run_id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "import":
        if not args.input:
            print("ERROR: --input required for import command", file=sys.stderr)
            sys.exit(1)
        new_id = store.import_session(args.input, new_run_id=args.new_run_id)
        print(f"Session imported as: {new_id}")

    elif args.command == "feedback":
        if not args.run_id:
            print("ERROR: --run-id required for feedback command", file=sys.stderr)
            sys.exit(1)
        if args.rating is None:
            print("ERROR: --rating required for feedback command", file=sys.stderr)
            sys.exit(1)
        success = store.save_feedback(args.run_id, args.rating, args.note)
        if success:
            print(f"Feedback saved for {args.run_id}: rating={args.rating}, note='{args.note}'")
            # Also update skill stats with this rating
            tracker.record_batch_from_session(args.run_id)
        else:
            print(f"ERROR: Could not save feedback for {args.run_id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "stats":
        if args.skill_id:
            stat = tracker.get_skill_stats(args.skill_id)
            if stat:
                print(json.dumps(stat, indent=2, ensure_ascii=False))
            else:
                print(f"No stats for skill: {args.skill_id}")
        else:
            top = tracker.get_top_skills(limit=10)
            print(f"\n{'=' * 60}")
            print(f"TOP SKILLS BY USAGE")
            print(f"{'=' * 60}")
            for s in top:
                print(f"  {s['skill_id']:30} | uses: {s['total_uses']:3} | success: {s['success_rate']:.0%} | avg rating: {s.get('average_rating', 0):.1f}")
            print()

    elif args.command == "resume":
        if not args.run_id:
            print("ERROR: --run-id required for resume command", file=sys.stderr)
            sys.exit(1)
        resume_data = store.resume_session(args.run_id)
        if not resume_data:
            print(f"ERROR: Session not found: {args.run_id}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(resume_data, indent=2, ensure_ascii=False))

    elif args.command == "record":
        # Record a session from an existing run directory
        if not args.run_id:
            print("ERROR: --run-id required for record command", file=sys.stderr)
            sys.exit(1)
        run_dir = Path(workspace_path) / "runs" / args.run_id
        if not run_dir.exists():
            print(f"ERROR: Run directory not found: {run_dir}", file=sys.stderr)
            sys.exit(1)
        run_data = store._read_json(run_dir / "run.json", {})
        task = run_data.get("task", "")
        selected_skills = run_data.get("selected_skills", [])
        status = run_data.get("status", "recorded")
        store.record_session(args.run_id, task, selected_skills, run_dir, status)
        # Also update skill stats
        tracker.record_batch_from_session(args.run_id)
        print(f"Session recorded: {args.run_id}")

    print(f"\n[Phase 5] Session Context & Memory command complete.")


if __name__ == "__main__":
    main()
