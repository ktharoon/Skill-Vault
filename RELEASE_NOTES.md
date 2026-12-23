# Skill Vault v0.1.0 — Release Notes

## What's New

Skill Vault is a local AI skill orchestrator that turns your folder of `SKILL.md` files into an intelligent, self-improving automation system. It indexes, connects, selects, chains, executes, and visualizes skills — all from your local machine.

## Features

### Core Engine
- **Skill Indexer**: Scans any folder of `SKILL.md` files, extracts frontmatter (name, description, allowed tools, inputs, outputs, event triggers), auto-categorizes skills, and generates `skills-index.json`
- **Connection Network**: Auto-detects bidirectional links between skills from `SKILL.md` text, with relationship types (`depends-on`, `references`, `similar-to`, `part-of`) and manual override support
- **Agent Selection**: Questionnaire-driven skill selection with scoring based on category, tags, descriptions, and connection strength. Dependency-resolved execution order via topological sort
- **Orchestration**: Shared blackboard (`context.json`), event bus (`events.jsonl`), per-run state tracking, deadlock detection, and agent-callback execution interface
- **Session Memory**: Session store with run logs, feedback (ratings + notes), context snapshots, cross-session resume, export/import, and per-skill usage statistics
- **Heuristic Learning**: Skill pairing success matrix, chain pattern detection, user preference modeling, anti-pattern detection, smart re-ranking, and epsilon-greedy exploration to prevent fixation

### Visualization
- **3D Network Dashboard**: Three.js-based visualizer with skills as nodes, connections as edges, category-based clustering, live status colors, orbit camera, search, and click-to-inspect
- **Live WebSocket Updates**: Real-time skill execution status broadcast to the dashboard
- **Run Control Panel**: Execute skill chains directly from the dashboard UI

### Integration
- **MCP Server**: stdio-based MCP server exposing 7 tools (`list_skills`, `get_skill`, `interview`, `select_skills`, `run_skill_chain`, `get_graph`, `get_run_status`) for Claude Desktop and other AI clients
- **FastAPI Gateway**: REST API at `localhost:8000` with `/skills`, `/graph`, `/runs`, `/run`, `/status`, and WebSocket `/ws`
- **CLI**: `skill-vault` command with `quickstart`, `setup`, `serve`, `mcp`, `status`, `pack-export`, `pack-import`

### Packaging
- **PyPI Package**: `pip install skill-vault`
- **PowerShell Installer**: `iwr -useb https://raw.githubusercontent.com/ktharoon/Skill-Vault/main/install.ps1 | iex`
- **Skill Packs**: Export/import individual skills as `.skillpack` ZIP files for sharing between users

## Installation

```bash
pip install skill-vault
skill-vault quickstart --skills-path "C:\Users\Tharoon\Downloads\skills"
skill-vault serve
```

Then open `http://localhost:8000` for the dashboard.

## Connecting to Claude Desktop

Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "skill-vault": {
      "command": "python",
      "args": ["-m", "vault.mcp_server"],
      "env": {
        "SKILLS_PATH": "C:/Users/Tharoon/Downloads/skills"
      }
    }
  }
}
```

## Repository

https://github.com/ktharoon/Skill-Vault

## License

MIT