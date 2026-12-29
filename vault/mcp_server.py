"""Model Context Protocol (MCP) server for Skill Vault.

Exposes skill discovery, selection, and execution as MCP tools over stdio.
Claude Desktop connects via: command: python, args: ["-m", "vault.mcp_server"]
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib import request, error

from vault.paths import skills_path, workspace_path


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

SKILLS_PATH = skills_path()
VAULT_WORKSPACE = workspace_path()
INDEX_PATH = SKILLS_PATH / "skills-index.json"
LINKS_PATH = SKILLS_PATH / "skills-links.json"
RUNS_PATH = VAULT_WORKSPACE / "runs"
GATEWAY_URL = os.environ.get("VAULT_GATEWAY_URL", "http://localhost:8000")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_json(path: Path, default: Any = None) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _load_skills() -> List[Dict[str, Any]]:
    data = _load_json(INDEX_PATH, {"skills": []})
    return data.get("skills", [])


def _load_links() -> List[Dict[str, Any]]:
    data = _load_json(LINKS_PATH, {"links": []})
    return data.get("links", [])


def _http_post(url: str, payload: Dict[str, Any], timeout: int = 30) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except error.URLError as e:
        return {"error": f"gateway unreachable: {e}"}
    except json.JSONDecodeError as e:
        return {"error": f"invalid gateway response: {e}"}


# ---------------------------------------------------------------------------
# MCP protocol
# ---------------------------------------------------------------------------

MCP_TOOLS = [
    {
        "name": "list_skills",
        "description": "List all indexed skills from the local skill vault.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_skill",
        "description": "Get detailed information about a specific skill by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_id": {"type": "string", "description": "The skill folder/ID"},
            },
            "required": ["skill_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "interview",
        "description": "Return the questionnaire questions for skill selection.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "select_skills",
        "description": "Score and rank skills for a task, returning a dependency-resolved chain.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "What you want to build"},
                "domain": {"type": "string", "description": "Domain (web UI, 3D, game dev, document, automation, illustration)"},
                "output": {"type": "string", "description": "Desired output (HTML, Three.js scene, PDF, spreadsheet, SVG, code)"},
                "style": {"type": "string", "description": "Style aesthetic (minimalist, brutalist, premium, retro, cosmic, flat, neon)"},
                "constraints": {"type": "string", "description": "Technical constraints (mobile-first, 60fps, read-only, React, Python)"},
            },
            "required": ["task"],
            "additionalProperties": False,
        },
    },
    {
        "name": "run_skill_chain",
        "description": "Execute a skill chain through the local gateway.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "Task description"},
                "skills": {"type": "array", "items": {"type": "string"}, "description": "Skill IDs to run in order"},
            },
            "required": ["task", "skills"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_graph",
        "description": "Get 3D visualization graph data (nodes and edges).",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_run_status",
        "description": "Get the status and outputs of a past run.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
            },
            "required": ["run_id"],
            "additionalProperties": False,
        },
    },
]


def _tool_list() -> Dict[str, Any]:
    return {"tools": MCP_TOOLS}


def _tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "list_skills":
        skills = _load_skills()
        return {
            "skills": [
                {
                    "id": s["id"],
                    "name": s.get("name", s["id"]),
                    "description": s.get("description", ""),
                    "category": s.get("category", "General"),
                    "tags": s.get("tags", []),
                }
                for s in skills
            ],
            "total": len(skills),
        }

    if name == "get_skill":
        skill_id = args.get("skill_id", "")
        skills = {s["id"]: s for s in _load_skills()}
        if skill_id not in skills:
            return {"error": f"skill not found: {skill_id}"}
        md_path = SKILLS_PATH / skill_id / "SKILL.md"
        if not md_path.is_file():
            return {"error": f"SKILL.md not found: {md_path}"}
        skill = {k: v for k, v in skills[skill_id].items() if k != "related"}
        skill["instructions"] = md_path.read_text(encoding="utf-8", errors="replace")
        return skill

    if name == "interview":
        return {
            "questions": [
                {"id": "domain", "question": "What domain is this task in?"},
                {"id": "output", "question": "What should the output be?"},
                {"id": "style", "question": "What style or aesthetic?"},
                {"id": "constraints", "question": "Any technical constraints?"},
                {"id": "depth", "question": "How much detail do you need?"},
            ],
        }

    if name == "select_skills":
        task = args.get("task", "")
        answers = {
            "domain": args.get("domain", ""),
            "output": args.get("output", ""),
            "style": args.get("style", ""),
            "constraints": args.get("constraints", ""),
            "depth": "",
        }

        # Simple keyword-based scoring
        skills = _load_skills()
        scored = []
        task_lower = task.lower()
        all_text = f"{task_lower} {answers['domain']} {answers['output']} {answers['style']} {answers['constraints']}"

        for s in skills:
            score = 0.0
            skill_tags = [t.lower() for t in s.get("tags", [])]
            skill_desc = s.get("description", "").lower()
            skill_cat = s.get("category", "").lower()

            # Category match
            for kw in ["web", "ui", "react", "landing"]:
                if kw in all_text and kw in skill_cat:
                    score += 0.3
            for kw in ["3d", "three", "webgl", "mesh", "material"]:
                if kw in all_text and kw in skill_cat:
                    score += 0.3
            for kw in ["game", "unity", "godot", "npc"]:
                if kw in all_text and kw in skill_cat:
                    score += 0.3

            # Tag match
            for tag in skill_tags:
                if tag in all_text:
                    score += 0.1

            # Description match
            for kw in all_text.split():
                if len(kw) > 3 and kw in skill_desc:
                    score += 0.05

            if score > 0:
                scored.append((score, s))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:6]

        return {
            "task": task,
            "selected": [
                {
                    "position": i + 1,
                    "skill_id": s["id"],
                    "skill_name": s.get("name", s["id"]),
                    "category": s.get("category", "General"),
                    "score": round(score, 2),
                }
                for i, (score, s) in enumerate(top)
            ],
        }

    if name == "run_skill_chain":
        task = args.get("task", "")
        skills = args.get("skills", [])
        if not skills:
            return {"error": "no skills specified"}

        result = _http_post(
            f"{GATEWAY_URL}/run",
            {"task": task, "skills": skills, "mode": "followups"},
        )
        return result

    if name == "get_graph":
        skills = _load_skills()
        links = _load_links()
        nodes = [
            {"id": s["id"], "name": s.get("name", s["id"]), "category": s.get("category", "General")}
            for s in skills
        ]
        edges = [
            {"source": l["from"], "target": l["to"], "type": l.get("type", "references")}
            for l in links
        ]
        return {"nodes": nodes, "edges": edges}

    if name == "get_run_status":
        run_id = args.get("run_id", "")
        run_path = RUNS_PATH / run_id / "run.json"
        if not run_path.exists():
            return {"error": f"run not found: {run_id}"}
        data = _load_json(run_path, {})
        return data

    return {"error": f"unknown tool: {name}"}


# ---------------------------------------------------------------------------
# MCP stdio loop
# ---------------------------------------------------------------------------

def _send(message: Dict[str, Any]) -> None:
    line = json.dumps(message, ensure_ascii=False)
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def _read_line() -> Optional[str]:
    line = sys.stdin.readline()
    if not line:
        return None
    return line.strip()


def run() -> None:
    """Main MCP stdio loop. Read JSON-RPC messages from stdin, write responses to stdout."""
    # MCP messages are UTF-8; Windows pipes default to a legacy code page
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")

    while True:
        line = _read_line()
        if line is None:
            break

        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue

        method = msg.get("method", "")
        params = msg.get("params", {}) or {}
        msg_id = msg.get("id")

        # Handle initialize
        if method == "initialize":
            _send({
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "skill-vault", "version": "0.1.0"},
                },
            })
            continue

        # Notifications have no id and must not get a reply
        if msg_id is None:
            continue

        if method == "ping":
            _send({"jsonrpc": "2.0", "id": msg_id, "result": {}})
            continue

        if method == "tools/list":
            _send({"jsonrpc": "2.0", "id": msg_id, "result": _tool_list()})
            continue

        if method == "tools/call":
            tool_name = params.get("name", "")
            tool_args = params.get("arguments", {})
            try:
                result = _tool_call(tool_name, tool_args)
                # Tool results must be wrapped in a list of content blocks
                _send({
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                        "isError": "error" in result and "run_id" not in result,
                    },
                })
            except Exception as e:
                _send({
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32603, "message": str(e)},
                })
            continue

        # Unknown method
        _send({
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"method not found: {method}"},
        })


if __name__ == "__main__":
    run()