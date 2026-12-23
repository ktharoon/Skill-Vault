#!/usr/bin/env python3
"""
Phase 4: Orchestration & Execution
Agent-driven execution engine for the Skill Vault orchestrator.

Manages:
- Shared blackboard (context.json + events.jsonl)
- Run state tracking (queued -> running -> completed/failed)
- Dependency-resolved execution order
- Autonomous event-triggered execution
- Deadlock detection
- Skill execution via the Skill tool (agent acts as runtime)

Usage:
    python phase4_orchestrator.py --index "C:\\Users\\Tharoon\\Downloads\\skills-index.json" --links "C:\\Users\\Tharoon\\Downloads\\skills-links.json" --chain "C:\\Users\\Tharoon\\Downloads\\selection-chain.json" --workspace "C:\\Users\\Tharoon\\vault-workspace"
"""

import os
import re
import json
import sys
import argparse
import uuid
from pathlib import Path
from datetime import datetime, timezone
from collections import deque, Counter


# ---------------------------------------------------------------------------
# Vault workspace / blackboard
# ---------------------------------------------------------------------------

class VaultWorkspace:
    """
    Manages the shared blackboard for the skill vault.
    Files:
      context.json  - Global shared state (key-value store)
      events.jsonl  - Append-only log of skill events
      runs/         - Per-run execution history
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.context_path = self.workspace_path / "context.json"
        self.events_path = self.workspace_path / "events.jsonl"
        self.runs_path = self.workspace_path / "runs"
        self._ensure_structure()

    def _ensure_structure(self):
        """Create workspace directories and initial files if they don't exist."""
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        self.runs_path.mkdir(parents=True, exist_ok=True)

        if not self.context_path.exists():
            self._write_json(self.context_path, {})

        if not self.events_path.exists():
            # Create empty events log
            with open(self.events_path, "w", encoding="utf-8") as f:
                pass

    def _write_json(self, path: Path, data: dict):
        """Write JSON data to a file atomically."""
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp_path.replace(path)

    def read_context(self) -> dict:
        """Read the full shared context."""
        try:
            with open(self.context_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def write_context(self, key: str, value, skill_id: str = None):
        """
        Write a value to the shared context under a key.
        Optionally record which skill wrote it.
        """
        context = self.read_context()
        context[key] = {
            "value": value,
            "updated_by": skill_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self._write_json(self.context_path, context)

    def read_context_key(self, key: str):
        """Read a single key from the shared context."""
        context = self.read_context()
        entry = context.get(key)
        if entry is None:
            return None
        if isinstance(entry, dict) and "value" in entry:
            return entry["value"]
        return entry

    def emit_event(self, skill_id: str, event_type: str, payload: dict = None):
        """
        Append an event to the event log.
        Events are the mechanism for skills to communicate autonomously.
        """
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "skill_id": skill_id,
            "type": event_type,
            "payload": payload or {},
        }
        with open(self.events_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def read_events(self, since_event_id: str = None) -> list:
        """
        Read all events, or only events after a given event_id.
        """
        events = []
        if not self.events_path.exists():
            return events
        with open(self.events_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    if since_event_id and event.get("event_id") == since_event_id:
                        break
                    events.append(event)
                except json.JSONDecodeError:
                    continue
        return events

    def get_events_since(self, after_timestamp: str) -> list:
        """Get events after a given timestamp."""
        events = []
        if not self.events_path.exists():
            return events
        with open(self.events_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    if event.get("timestamp", "") > after_timestamp:
                        events.append(event)
                except json.JSONDecodeError:
                    continue
        return events

    def create_run(self, run_id: str, task: str, selected_skills: list) -> Path:
        """Initialize a new run directory and return its path."""
        run_dir = self.runs_path / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        run_meta = {
            "run_id": run_id,
            "task": task,
            "status": "running",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "selected_skills": selected_skills,
            "skill_states": {},
        }

        self._write_json(run_dir / "run.json", run_meta)
        self._write_json(run_dir / "outputs.json", {})
        return run_dir

    def update_run_status(self, run_dir: Path, status: str):
        """Update the overall run status."""
        run_path = run_dir / "run.json"
        try:
            with open(run_path, "r", encoding="utf-8") as f:
                run_meta = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            run_meta = {}

        run_meta["status"] = status
        run_meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(run_path, run_meta)

    def update_skill_state(self, run_dir: Path, skill_id: str, state: str,
                           output: any = None, error: str = None):
        """Update the state of a skill within a run."""
        run_path = run_dir / "run.json"
        try:
            with open(run_path, "r", encoding="utf-8") as f:
                run_meta = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            run_meta = {}

        if "skill_states" not in run_meta:
            run_meta["skill_states"] = {}

        run_meta["skill_states"][skill_id] = {
            "state": state,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "output": output,
            "error": error,
        }

        # Update overall run status
        states = [s["state"] for s in run_meta["skill_states"].values()]
        if all(s == "completed" for s in states):
            run_meta["status"] = "completed"
        elif any(s == "failed" for s in states):
            run_meta["status"] = "failed"
        elif any(s == "running" for s in states):
            run_meta["status"] = "running"
        else:
            run_meta["status"] = "queued"

        run_meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json(run_path, run_meta)

    def save_skill_output(self, run_dir: Path, skill_id: str, output: any):
        """Save a skill's output to the run outputs file."""
        outputs_path = run_dir / "outputs.json"
        try:
            with open(outputs_path, "r", encoding="utf-8") as f:
                outputs = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            outputs = {}

        outputs[skill_id] = output
        self._write_json(outputs_path, outputs)

    def get_run_outputs(self, run_dir: Path) -> dict:
        """Get all skill outputs for a run."""
        outputs_path = run_dir / "outputs.json"
        try:
            with open(outputs_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}


# ---------------------------------------------------------------------------
# Deadlock detection
# ---------------------------------------------------------------------------

class DeadlockDetector:
    """
    Detects circular wait conditions in the skill execution graph.
    A deadlock occurs when two or more skills wait for each other's events
    indefinitely, forming a cycle.
    """

    def __init__(self, links_data: dict):
        self.links = links_data.get("links", [])
        self.dependency_graph = self._build_dependency_graph()

    def _build_dependency_graph(self) -> dict:
        """Build a graph: skill -> set of skills it depends on."""
        graph = {}
        for link in self.links:
            source = link["from"]
            target = link["to"]
            rel_type = link["type"]

            if rel_type == "depends-on":
                # source depends on target
                if source not in graph:
                    graph[source] = set()
                graph[source].add(target)

        return graph

    def detect_deadlock(self, active_skills: list) -> list:
        """
        Check if the active skills contain a dependency cycle.
        Returns the cycle as a list of skill IDs if found, else empty list.
        """
        active_set = set(active_skills)

        # Build subgraph for active skills only
        subgraph = {}
        for skill in active_skills:
            deps = self.dependency_graph.get(skill, set())
            subgraph[skill] = deps & active_set

        # DFS-based cycle detection
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {skill: WHITE for skill in active_skills}
        parent = {skill: None for skill in active_skills}

        def dfs(node):
            color[node] = GRAY
            for neighbor in subgraph.get(node, set()):
                if color[neighbor] == GRAY:
                    # Found a cycle - reconstruct it
                    cycle = [neighbor, node]
                    curr = node
                    while curr != neighbor and curr is not None:
                        curr = parent[curr]
                        if curr is not None:
                            cycle.append(curr)
                    cycle.reverse()
                    return cycle
                elif color[neighbor] == WHITE:
                    parent[neighbor] = node
                    result = dfs(neighbor)
                    if result:
                        return result
            color[node] = BLACK
            return None

        for skill in active_skills:
            if color[skill] == WHITE:
                cycle = dfs(skill)
                if cycle:
                    return cycle

        return []


# ---------------------------------------------------------------------------
# Execution engine
# ---------------------------------------------------------------------------

class SkillOrchestrator:
    """
    Main execution engine for the Skill Vault.
    Coordinates skill execution, blackboard state, and event-driven triggering.
    """

    def __init__(self, index_data: dict, links_data: dict, workspace: VaultWorkspace):
        self.index_data = index_data
        self.links_data = links_data
        self.workspace = workspace
        self.skills_by_id = {s["id"]: s for s in index_data.get("skills", [])}
        self.deadlock_detector = DeadlockDetector(links_data)
        self.event_skill_map = self._build_event_skill_map()

    def _build_event_skill_map(self) -> dict:
        """
        Build a map: event_type -> list of skill IDs that listen to it.
        Uses the 'listens_to' field from each skill's frontmatter.
        """
        event_map = {}
        for skill_id, skill in self.skills_by_id.items():
            listens_to = skill.get("listens_to", [])
            for event_type in listens_to:
                if event_type not in event_map:
                    event_map[event_type] = []
                event_map[event_type].append(skill_id)
        return event_map

    def resolve_execution_order(self, selected_skill_ids: list) -> list:
        """
        Resolve dependency-resolved execution order using topological sort.
        Skills with 'depends-on' relationships run first.
        """
        selected_set = set(selected_skill_ids)
        depends_on = {sid: set() for sid in selected_skill_ids}

        for link in self.links_data.get("links", []):
            source = link["from"]
            target = link["to"]
            rel_type = link["type"]

            if source in selected_set and target in selected_set:
                if rel_type == "depends-on":
                    depends_on[source].add(target)

        # Kahn's algorithm
        in_degree = {sid: 0 for sid in selected_skill_ids}
        adj = {sid: [] for sid in selected_skill_ids}

        for sid in selected_skill_ids:
            for dep in depends_on[sid]:
                if dep in adj:
                    adj[dep].append(sid)
                    in_degree[sid] += 1

        queue = deque(sorted([sid for sid in selected_skill_ids if in_degree[sid] == 0]))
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

    def check_deadlock(self, active_skills: list) -> list:
        """Check for deadlock among active skills. Returns cycle if found."""
        return self.deadlock_detector.detect_deadlock(active_skills)

    def get_event_triggered_skills(self, event_type: str) -> list:
        """Get skills that listen to a specific event type."""
        return self.event_skill_map.get(event_type, [])

    def emit_and_propagate(self, skill_id: str, event_type: str,
                           payload: dict, run_dir: Path,
                           max_depth: int = 10) -> list:
        """
        Emit an event and propagate to listening skills.
        Returns list of newly triggered skill IDs.
        """
        event = self.workspace.emit_event(skill_id, event_type, payload)
        triggered = []

        listeners = self.get_event_triggered_skills(event_type)
        for listener_id in listeners:
            # Only trigger if listener hasn't completed yet
            listener_state = self._get_skill_state(run_dir, listener_id)
            if listener_state not in ("completed", "failed"):
                triggered.append(listener_id)

        return triggered

    def _get_skill_state(self, run_dir: Path, skill_id: str) -> str:
        """Get the current state of a skill in a run."""
        run_path = run_dir / "run.json"
        try:
            with open(run_path, "r", encoding="utf-8") as f:
                run_meta = json.load(f)
            states = run_meta.get("skill_states", {})
            return states.get(skill_id, {}).get("state", "queued")
        except (FileNotFoundError, json.JSONDecodeError):
            return "queued"

    def execute_chain(self, run_id: str, task: str,
                      selected_skills: list,
                      agent_execute_callback=None,
                      dry_run: bool = False) -> dict:
        """
        Execute a skill chain in dependency order.

        If agent_execute_callback is provided, it is called for each skill
        with (skill_id, skill_def, context) and should return the skill output.
        This is where the agent (Claude) invokes the skill via the Skill tool.

        If dry_run is True, skills are marked as completed without invoking
        the callback — useful for testing and validation.

        Returns the final run result.
        """
        run_dir = self.workspace.create_run(run_id, task, selected_skills)

        # Resolve execution order
        execution_order = self.resolve_execution_order(selected_skills)

        # Check for deadlock before starting
        deadlock_cycle = self.check_deadlock(selected_skills)
        if deadlock_cycle:
            self.workspace.update_run_status(run_dir, "failed")
            return {
                "run_id": run_id,
                "status": "failed",
                "error": "deadlock_detected",
                "deadlock_cycle": deadlock_cycle,
                "message": f"Deadlock detected among skills: {' -> '.join(deadlock_cycle)}",
            }

        # Initialize all skills as queued
        for skill_id in selected_skills:
            self.workspace.update_skill_state(run_dir, skill_id, "queued")

        results = {}
        completed = set()
        failed = set()
        event_log_position = 0

        # Execute in order
        for skill_id in execution_order:
            if skill_id in failed:
                # Skip skills that depend on failed skills
                self.workspace.update_skill_state(run_dir, skill_id, "failed",
                                                  error="dependency_failed")
                continue

            skill_def = self.skills_by_id.get(skill_id)
            if not skill_def:
                self.workspace.update_skill_state(run_dir, skill_id, "failed",
                                                  error="skill_not_found")
                failed.add(skill_id)
                continue

            # Mark as running
            self.workspace.update_skill_state(run_dir, skill_id, "running")

            # Build context from blackboard
            context = self.workspace.read_context()
            recent_events = self.workspace.get_events_since(
                event_log_position if event_log_position > 0 else ""
            ) if event_log_position > 0 else []

            # Execute via agent callback or dry-run simulation
            try:
                if dry_run:
                    output = {
                        "status": "completed",
                        "skill_id": skill_id,
                        "message": f"Dry-run: simulated execution of {skill_id}",
                        "skill_def": skill_def,
                        "dry_run": True,
                    }
                elif agent_execute_callback:
                    output = agent_execute_callback(skill_id, skill_def, context)
                else:
                    # No callback - record as pending manual execution
                    output = {
                        "status": "pending_manual",
                        "message": f"Skill {skill_id} requires manual execution by agent",
                        "skill_def": skill_def,
                    }

                # Save output
                self.workspace.save_skill_output(run_dir, skill_id, output)
                self.workspace.update_skill_state(run_dir, skill_id, "completed",
                                                  output=output)
                results[skill_id] = output
                completed.add(skill_id)

                # Write output to blackboard context
                output_key = f"skill_{skill_id}_output"
                self.workspace.write_context(output_key, output, skill_id=skill_id)

                # Emit completion event
                self.workspace.emit_event(skill_id, "skill_completed", {
                    "output": output,
                })

                # Check for event-triggered skills
                triggered = self.emit_and_propagate(
                    skill_id, "skill_completed", output, run_dir
                )
                for triggered_id in triggered:
                    if triggered_id not in completed and triggered_id not in failed:
                        # Insert triggered skill into execution flow
                        self.workspace.update_skill_state(run_dir, triggered_id, "queued")

            except Exception as exc:
                error_msg = str(exc)
                self.workspace.update_skill_state(run_dir, skill_id, "failed",
                                                  error=error_msg)
                results[skill_id] = {"error": error_msg}
                failed.add(skill_id)

                # Emit failure event
                self.workspace.emit_event(skill_id, "skill_failed", {
                    "error": error_msg,
                })

        # Final run status
        all_completed = all(sid in completed for sid in selected_skills)
        any_failed = len(failed) > 0

        if all_completed:
            final_status = "completed"
        elif any_failed:
            final_status = "failed"
        else:
            final_status = "partial"

        self.workspace.update_run_status(run_dir, final_status)

        return {
            "run_id": run_id,
            "status": final_status,
            "task": task,
            "execution_order": execution_order,
            "completed": list(completed),
            "failed": list(failed),
            "results": results,
            "outputs": self.workspace.get_run_outputs(run_dir),
        }


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Phase 4 Orchestrator: execute skill chains with blackboard and event bus"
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
        "--chain",
        default=None,
        help="Path to selection-chain.json (output from Phase 3)",
    )
    parser.add_argument(
        "--workspace",
        default=r"C:\Users\Tharoon\vault-workspace",
        help="Vault workspace directory (default: C:\\Users\\Tharoon\\vault-workspace)",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Custom run ID (auto-generated if not provided)",
    )
    parser.add_argument(
        "--task",
        default="",
        help="Task description for the run",
    )
    args = parser.parse_args()

    index_path = args.index
    links_path = args.links
    chain_path = args.chain
    workspace_path = args.workspace
    run_id = args.run_id or f"run-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    print(f"[Phase 4] Orchestrator & Execution")
    print(f"  Run ID: {run_id}")
    print(f"  Workspace: {workspace_path}")
    print()

    # Load index
    try:
        with open(index_path, "r", encoding="utf-8") as f:
            index_data = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Index file not found: {index_path}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in index: {exc}", file=sys.stderr)
        sys.exit(1)

    # Load links
    try:
        with open(links_path, "r", encoding="utf-8") as f:
            links_data = json.load(f)
    except FileNotFoundError:
        print(f"WARNING: Links file not found, proceeding with empty graph: {links_path}")
        links_data = {"links": []}
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in links: {exc}", file=sys.stderr)
        sys.exit(1)

    skills = index_data.get("skills", [])
    print(f"  Loaded {len(skills)} skills from index")
    print(f"  Loaded {len(links_data.get('links', []))} links from connection graph")

    # Load selection chain
    selected_skills = []
    if chain_path and os.path.isfile(chain_path):
        try:
            with open(chain_path, "r", encoding="utf-8") as f:
                chain_data = json.load(f)
            chain = chain_data.get("selection_chain", [])
            selected_skills = [entry["skill_id"] for entry in chain]
            print(f"  Loaded {len(selected_skills)} skills from selection chain")
            if not args.task:
                args.task = chain_data.get("task", "")
        except (json.JSONDecodeError, KeyError) as exc:
            print(f"WARNING: Could not parse chain file: {exc}")
    else:
        print("  No chain file provided - will run with empty skill list")

    # Initialize workspace
    workspace = VaultWorkspace(workspace_path)

    # Create orchestrator
    orchestrator = SkillOrchestrator(index_data, links_data, workspace)

    # Execute chain (no agent callback - manual mode)
    # In production, the agent (Claude) would provide the callback
    result = orchestrator.execute_chain(
        run_id=run_id,
        task=args.task,
        selected_skills=selected_skills,
        agent_execute_callback=None,  # Agent provides this at runtime
    )

    # Print results
    print(f"\n{'=' * 60}")
    print(f"ORCHESTRATION RESULT")
    print(f"{'=' * 60}")
    print(f"Run ID: {result['run_id']}")
    print(f"Status: {result['status']}")
    print(f"Task: {result['task']}")
    print(f"Execution order: {' -> '.join(result['execution_order'])}")
    print(f"Completed: {len(result['completed'])}/{len(selected_skills)}")
    print(f"Failed: {len(result['failed'])}")

    if result.get("deadlock_cycle"):
        print(f"Deadlock cycle: {' -> '.join(result['deadlock_cycle'])}")

    print(f"\nSkill states:")
    for skill_id in selected_skills:
        state = result["results"].get(skill_id, {}).get("status", "unknown")
        print(f"  - {skill_id}: {state}")

    print(f"\n[Phase 4] Orchestrator & Execution complete.")
    print(f"  Run data saved to: {workspace_path}/runs/{run_id}/")


if __name__ == "__main__":
    main()
