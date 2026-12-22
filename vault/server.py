"""Minimal FastAPI server for Skill Vault gateway."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import os
import json
from pathlib import Path

app = FastAPI(title="Skill Vault Gateway", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


@app.get("/")
async def root():
    return {"service": "Skill Vault Gateway", "version": "0.1.0", "status": "running"}


@app.get("/status")
async def status():
    skills_path = os.environ.get("SKILLS_PATH", "C:\\Users\\Tharoon\\Downloads\\skills")
    index_path = Path(skills_path).parent / "skills-index.json"
    skills_loaded = 0
    if index_path.exists():
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                skills_loaded = len(data.get("skills", []))
        except Exception:
            pass
    return {
        "status": "ok",
        "skills_loaded": skills_loaded,
        "skills_path": skills_path,
    }


@app.get("/skills")
async def list_skills():
    skills_path = os.environ.get("SKILLS_PATH", "C:\\Users\\Tharoon\\Downloads\\skills")
    index_path = Path(skills_path).parent / "skills-index.json"
    if index_path.exists():
        with open(index_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("skills", [])
    return []


@app.post("/interview")
async def interview(answers: Optional[Dict[str, Any]] = None):
    """Start or continue the questionnaire flow."""
    return {
        "status": "started",
        "questions": [
            {"id": "domain", "question": "What domain is this task in?"},
            {"id": "output", "question": "What should the output be?"},
            {"id": "style", "question": "What style or aesthetic?"},
            {"id": "constraints", "question": "Any technical constraints?"},
            {"id": "depth", "question": "How much detail do you need?"},
        ],
    }


@app.post("/select")
async def select_skills(answers: Dict[str, Any]):
    """Select skill chain based on interview answers."""
    return {
        "status": "selected",
        "skills": [],
        "reasoning": "Use the vault.select_skills Python module directly for full selection.",
    }


@app.post("/run")
async def run_chain(chain: Dict[str, Any]):
    """Execute a skill chain."""
    return {
        "status": "accepted",
        "run_id": None,
        "message": "Use the vault.orchestrator Python module directly for full execution.",
    }


@app.get("/graph")
async def get_graph():
    """Get 3D visualization data."""
    skills_path = os.environ.get("SKILLS_PATH", "C:\\Users\\Tharoon\\Downloads\\skills")
    index_path = Path(skills_path).parent / "skills-index.json"
    links_path = Path(skills_path).parent / "skills-links.json"

    nodes = []
    edges = []

    if index_path.exists():
        with open(index_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for s in data.get("skills", []):
            nodes.append({
                "id": s["id"],
                "name": s.get("name", s["id"]),
                "category": s.get("category", "General"),
            })

    if links_path.exists():
        with open(links_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for l in data.get("links", []):
            edges.append({
                "source": l["from"],
                "target": l["to"],
                "type": l.get("type", "references"),
            })

    return {"nodes": nodes, "edges": edges}