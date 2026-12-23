# Skill Vault

[![PyPI version](https://badge.fury.io/py/skill-vault.svg)](https://pypi.org/project/skill-vault/)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://pypi.org/project/skill-vault/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A local AI skill orchestrator that indexes, connects, selects, chains, executes, and visualizes skills from your personal skill library. Built for Claude Desktop and other AI agents via MCP.

---

## What it does

Skill Vault turns your folder of `SKILL.md` files into an intelligent, self-improving automation system:

| Phase | Component | Description |
|-------|-----------|-------------|
| 1 | **Index** | Scans all skill folders, parses frontmatter, auto-categorizes, generates `skills-index.json` |
| 2 | **Connect** | Builds a bidirectional connection graph between skills (`skills-links.json`) |
| 3 | **Select** | Interviews you (one question at a time), scores all skills, returns a dependency-resolved chain |
| 4 | **Orchestrate** | Executes skills in order through a shared blackboard with event-driven triggering |
| 5 | **Remember** | Persists session context, skill usage history, and user feedback for cross-session learning |
| 6 | **Learn** | Tracks skill pairing success, detects anti-patterns, prevents fixation via epsilon-greedy exploration |
| 7 | **Visualize** | 3D network dashboard (Three.js) showing skills as nodes and connections as beams |
| 8 | **Orchestrate (MCP)** | MCP server for Claude Desktop native integration |
| 9 | **Package** | PyPI package (`pip install skill-vault`) |

---

## Quick Start

### Install from PyPI (recommended)

```bash
pip install skill-vault
skill-vault quickstart --skills-path "C:\Users\Tharoon\Downloads\skills"
skill-vault serve
```

Then open `http://localhost:8000` for the 3D visualization dashboard.

### One-command install (PowerShell, Windows)

```powershell
iwr -useb https://raw.githubusercontent.com/ktharoon/Skill-Vault/main/install.ps1 | iex
```

### Manual setup from source

```bash
# Clone the repo
git clone https://github.com/ktharoon/Skill-Vault.git
cd Skill-Vault

# Install dependencies
pip install -r requirements.txt

# Point the vault at your skills folder
python -m vault.cli setup --skills-path "C:\Users\Tharoon\Downloads\skills"

# Start the gateway
python -m vault.cli serve

# Connect Claude Desktop via MCP (see INTEGRATE.md)
```

---

## CLI Commands

| Command | Description |
|---------|-------------|
| `skill-vault quickstart` | Full setup + start gateway |
| `skill-vault setup --skills-path PATH` | Scan skills folder and generate index |
| `skill-vault serve --port PORT` | Start the FastAPI gateway |
| `skill-vault mcp` | Run as MCP server for Claude Desktop |
| `skill-vault status` | Check gateway status |
| `skill-vault pack-export <skill_id> [output_path]` | Export a skill to a `.skillpack` file |
| `skill-vault pack-import <skill_pack_path> [skills_path]` | Import a `.skillpack` file |

---

## Connecting to Claude Desktop

Add the vault as an MCP server in your Claude Desktop config:

`%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "skill-vault": {
      "command": "python",
      "args": ["-m", "vault.mcp_server"],
      "env": {
        "SKILLS_PATH": "C:/Users/Tharoon/Downloads/skills",
        "VAULT_WORKSPACE": "C:/Users/Tharoon/vault-workspace"
      }
    }
  }
}
```

Then say to Claude:

> "Build a premium animated landing page."

Claude will interview you, select skills from your vault, and execute them.

---

## Repository Structure

```
Skill-Vault/
├── README.md
├── RELEASE_NOTES.md
├── ARCHITECTURE.md
├── INSTALL.md
├── INTEGRATE.md
├── requirements.txt
├── pyproject.toml
├── setup.py
├── .gitignore
├── vault/
│   ├── __init__.py
│   ├── cli.py              (Entry point)
│   ├── indexer.py          (Phase 1)
│   ├── linker.py           (Phase 2)
│   ├── selector.py         (Phase 3)
│   ├── orchestrator.py     (Phase 4)
│   ├── memory.py           (Phase 5)
│   ├── learning.py         (Phase 6)
│   ├── mcp_server.py       (Phase 8.5)
│   ├── skill_pack.py       (Phase 8.6)
│   └── server.py           (FastAPI gateway)
├── tests/
│   ├── __init__.py
│   ├── test_indexer.py
│   ├── test_selector.py
│   └── test_linker.py
├── visualizer/
│   └── index.html          (Three.js 3D dashboard)
├── examples/
│   └── sample-clean-skill.skillpack
└── install.ps1             (Windows one-liner installer)
```

## License

MIT License

## About

Built by Tharoon. Part of the "skill vault" local project.