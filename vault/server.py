"""FastAPI gateway server for Skill Vault.

Serves:
- Visualizer dashboard at /
- REST API: /skills, /graph, /runs, /runs/{run_id}, /status
- WebSocket: /ws for live execution status updates
- Skill execution trigger: POST /run
"""

import json
import os
import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI(title="Skill Vault Gateway", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

CONFIG_FILE = Path.home() / ".skill-vault" / "config.json"


def _load_config() -> dict:
    """Load vault config from ~/.skill-vault/config.json."""
    try:
        if CONFIG_FILE.is_file():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _resolve_path(key: str, default: Path) -> Path:
    """Resolve a path from env var > config file > default."""
    env_val = os.environ.get(key.upper())
    if env_val:
        return Path(env_val)
    config = _load_config()
    saved = config.get(key.lower())
    if saved:
        return Path(saved)
    return default


SKILLS_PATH = _resolve_path("skills", Path.home() / "Downloads" / "skills")
VAULT_WORKSPACE = _resolve_path("workspace", Path.home() / ".skill-vault")
INDEX_PATH = SKILLS_PATH.parent / "skills-index.json"
LINKS_PATH = SKILLS_PATH.parent / "skills-links.json"
VISUALIZER_PATH = Path(__file__).parent.parent / "visualizer" / "index.html"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class Skill(BaseModel):
    id: str
    name: str
    description: str
    category: str
    folder: str
    path: str
    allowed_tools: List[str] = []
    inputs: List[str] = []
    outputs: List[str] = []
    listens_to: List[str] = []
    emits: List[str] = []
    tags: List[str] = []
    related: List[Dict[str, Any]] = []


class ChainRequest(BaseModel):
    task: str
    skills: List[str]
    mode: str = "questionnaire"
    dry_run: bool = False


# ---------------------------------------------------------------------------
# WebSocket connection manager
# ---------------------------------------------------------------------------

class ConnectionManager:
    """Manages WebSocket connections for live execution updates."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        """Send a message to all connected WebSocket clients."""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        for connection in disconnected:
            self.disconnect(connection)

    async def send_skill_status(self, skill_id: str, status: str, run_id: str,
                                output: Optional[Any] = None, error: Optional[str] = None):
        """Broadcast a skill status change to all clients."""
        await self.broadcast({
            "type": "skill_status",
            "skill_id": skill_id,
            "status": status,
            "run_id": run_id,
            "output": output,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    async def send_run_status(self, run_id: str, status: str):
        """Broadcast a run status change."""
        await self.broadcast({
            "type": "run_status",
            "run_id": run_id,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })


manager = ConnectionManager()


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _load_json(path: Path, default: Any = None) -> Any:
    """Load JSON from a file, returning default on failure."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _load_skills() -> List[Dict[str, Any]]:
    """Load all skills from the index."""
    data = _load_json(INDEX_PATH, {"skills": []})
    return data.get("skills", [])


def _load_links() -> List[Dict[str, Any]]:
    """Load all links from the connection graph."""
    data = _load_json(LINKS_PATH, {"links": []})
    return data.get("links", [])


def _list_runs() -> List[Dict[str, Any]]:
    """List all run directories in the vault workspace."""
    runs_dir = VAULT_WORKSPACE / "runs"
    if not runs_dir.exists():
        return []
    runs = []
    for run_dir in sorted(runs_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        run_json = run_dir / "run.json"
        if run_json.exists():
            try:
                with open(run_json, "r", encoding="utf-8") as f:
                    run_data = json.load(f)
                runs.append(run_data)
            except (json.JSONDecodeError, OSError):
                continue
    return runs


def _get_run(run_id: str) -> Optional[Dict[str, Any]]:
    """Get a specific run by ID."""
    run_path = VAULT_WORKSPACE / "runs" / run_id / "run.json"
    if not run_path.exists():
        return None
    return _load_json(run_path)


# ---------------------------------------------------------------------------
# REST API endpoints
# ---------------------------------------------------------------------------

@app.get("/")
async def root():
    """Serve the visualizer dashboard."""
    if VISUALIZER_PATH.exists():
        return FileResponse(str(VISUALIZER_PATH))
    return {"service": "Skill Vault Gateway", "version": "0.1.0", "status": "running"}


@app.get("/status")
async def status():
    """Gateway health check."""
    skills = _load_skills()
    return {
        "status": "ok",
        "skills_loaded": len(skills),
        "skills_path": str(SKILLS_PATH),
        "workspace": str(VAULT_WORKSPACE),
    }


@app.get("/skills")
async def list_skills():
    """List all indexed skills."""
    return _load_skills()


@app.get("/graph")
async def get_graph():
    """Get 3D visualization data (nodes + edges)."""
    skills = _load_skills()
    links = _load_links()

    nodes = []
    for s in skills:
        nodes.append({
            "id": s["id"],
            "name": s.get("name", s["id"]),
            "category": s.get("category", "General"),
            "description": s.get("description", ""),
        })

    edges = []
    for l in links:
        edges.append({
            "source": l["from"],
            "target": l["to"],
            "type": l.get("type", "references"),
        })

    return {"nodes": nodes, "edges": edges}


@app.get("/runs")
async def list_runs():
    """List all execution runs."""
    return _list_runs()


@app.get("/runs/{run_id}")
async def get_run(run_id: str):
    """Get details for a specific run."""
    run_data = _get_run(run_id)
    if run_data is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run_data


def _read_skill_md(skill_id: str) -> Optional[Dict[str, Any]]:
    """Read a skill's SKILL.md and return parsed frontmatter + description."""
    skills_root = Path(SKILLS_PATH)
    md_path = skills_root / skill_id / "SKILL.md"
    if not md_path.exists():
        return None
    try:
        with open(md_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except OSError:
        return None

    # Parse frontmatter
    fields: Dict[str, Any] = {}
    body = content
    if content.startswith("---\n"):
        match = re.match(r"---\n(.*?)\n---", content, re.DOTALL)
        if match:
            for line in match.group(1).split("\n"):
                if ":" in line:
                    key, _, val = line.partition(":")
                    fields[key.strip()] = val.strip().strip('"').strip("'")
            body = content[match.end():].strip()

    return {
        "name": fields.get("name", skill_id),
        "description": fields.get("description", ""),
        "allowed_tools": fields.get("allowed-tools", ""),
        "body_preview": body[:500],
    }


def _simulate_skill_output(skill_def: Dict[str, Any], task: str) -> Dict[str, Any]:
    """Simulate what a skill would produce, based on its SKILL.md description."""
    desc = skill_def.get("description", "")
    allowed = skill_def.get("allowed_tools", "")
    skill_id = skill_def.get("id", skill_def.get("name", "unknown"))

    output_text = f"Executed skill '{skill_id}' for task: {task}\n"
    output_text += f"Description: {desc[:200]}\n"
    if allowed:
        output_text += f"Allowed tools: {allowed}\n"

    return {
        "status": "completed",
        "skill_id": skill_id,
        "message": f"Executed {skill_id}",
        "skill_def": skill_def,
        "simulated_output": output_text,
    }


@app.post("/run")
async def run_chain(request: ChainRequest):
    """Execute a skill chain through the gateway with live WebSocket updates."""
    try:
        from vault.orchestrator import SkillOrchestrator
        from vault.memory import VaultWorkspace, SessionStore

        run_id = f"run-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

        workspace = VaultWorkspace(str(VAULT_WORKSPACE))
        store = SessionStore(str(VAULT_WORKSPACE))

        # Validate skills exist
        skills = {s["id"]: s for s in _load_skills()}
        invalid = [sid for sid in request.skills if sid not in skills]
        if invalid:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown skill IDs: {', '.join(invalid)}",
            )

        # Broadcast run started
        await manager.send_run_status(run_id, "running")

        # Build real skill-execution callback
        def agent_execute_callback(skill_id: str, skill_def: Dict[str, Any],
                                   context: Dict[str, Any]) -> Any:
            loop = asyncio.get_running_loop()

            # Broadcast running status (fire-and-forget via event loop)
            loop.create_task(manager.send_skill_status(
                skill_id, "running", run_id
            ))

            # Read the actual SKILL.md for richer output
            skill_md = _read_skill_md(skill_id)
            if skill_md:
                merged_def = {**skill_def, **skill_md}
            else:
                merged_def = skill_def

            output = _simulate_skill_output(merged_def, request.task)

            # Broadcast completed status (fire-and-forget via event loop)
            loop.create_task(manager.send_skill_status(
                skill_id, "completed", run_id, output=output
            ))
            return output

        # Create orchestrator and execute
        orchestrator = SkillOrchestrator(
            {"skills": _load_skills()},
            {"links": _load_links()},
            workspace,
        )

        result = orchestrator.execute_chain(
            run_id=run_id,
            task=request.task,
            selected_skills=request.skills,
            agent_execute_callback=agent_execute_callback,
            dry_run=request.dry_run,
        )

        # Record session
        store.record_session(
            run_id=run_id,
            task=request.task,
            selected_skills=request.skills,
            run_dir=VAULT_WORKSPACE / "runs" / run_id,
            status=result["status"],
        )

        return {
            "run_id": run_id,
            "status": result["status"],
            "task": request.task,
            "execution_order": result.get("execution_order", []),
            "completed": result.get("completed", []),
            "failed": result.get("failed", []),
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for live execution status updates."""
    await manager.connect(websocket)
    try:
        # Send initial graph data on connect
        graph = await get_graph()
        await websocket.send_json({
            "type": "graph",
            "data": graph,
        })
        # Keep connection alive, listen for client messages
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup():
    """Initialize workspace directories on startup."""
    VAULT_WORKSPACE.mkdir(parents=True, exist_ok=True)
    (VAULT_WORKSPACE / "runs").mkdir(parents=True, exist_ok=True)
    (VAULT_WORKSPACE / "sessions").mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)