# Skill Vault

A local AI skill orchestrator that indexes, connects, selects, chains, executes, and visualizes skills from your personal skill library. Built for Claude Desktop and other AI agents via MCP.

## What it does

Skill Vault turns your folder of `SKILL.md` files into an intelligent, self-improving automation system:

1. **Index** — Scans all skill folders, parses frontmatter, auto-categorizes, and generates `skills-index.json`
2. **Connect** — Builds a bidirectional connection graph between skills (`skills-links.json`)
3. **Select** — Interviews you (one question at a time), scores all skills, and returns a dependency-resolved chain
4. **Orchestrate** — Executes skills in order through a shared blackboard with event-driven triggering
5. **Remember** — Persists session context, skill usage history, and user feedback for cross-session learning
6. **Learn** — Tracks skill pairing success, detects anti-patterns, and prevents fixation via epsilon-greedy exploration
7. **Visualize** — 3D network dashboard (Three.js) showing skills as nodes and connections as beams

## Architecture

```
Skill Vault
├── Indexer          → skills-index.json          (Phase 1)
├── Linker           → skills-links.json          (Phase 2)
├── Selector         → selection-chain.json       (Phase 3)
├── Orchestrator     → vault-workspace/runs/      (Phase 4)
├── Memory           → vault-workspace/sessions/  (Phase 5)
├── Learning         → vault-workspace/learning.json (Phase 6)
└── Visualizer       → Three.js 3D dashboard      (Phase 7)
```

## Quick Start

### One-command install (pip)

```bash
pip install skill-vault && skill-vault quickstart
```

### One-command install (PowerShell, Windows)

```powershell
iwr -useb https://raw.githubusercontent.com/ktharoon/Skill-Vault/main/install.ps1 | iex
```

### Manual setup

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

## Project Phases

| Phase | Component | Status |
|-------|-----------|--------|
| 0 | Foundation & Skill Contract | Complete |
| 1 | Skill Indexer & Onboarding | Complete |
| 2 | Connection Network (Bidirectional Graph) | Complete |
| 3 | Agent Integration & Selection | Complete |
| 4 | Orchestration & Execution | Complete |
| 5 | Session Context & Memory | Complete |
| 6 | Heuristic Learning & Anti-Fixation | Complete |
| 7 | 3D Visualization Dashboard | Planned |
| 8 | Packaging & Distribution | Planned |

## Repository Structure

```
Skill-Vault/
├── README.md
├── ARCHITECTURE.md
├── INSTALL.md
├── INTEGRATE.md
├── requirements.txt
├── .gitignore
├── vault/
│   ├── __init__.py
│   ├── indexer.py          (Phase 1)
│   ├── linker.py           (Phase 2)
│   ├── selector.py         (Phase 3)
│   ├── orchestrator.py     (Phase 4)
│   ├── memory.py           (Phase 5)
│   ├── learning.py         (Phase 6)
│   └── cli.py              (Entry point)
├── visualizer/
│   └── index.html          (Phase 7 - Three.js dashboard)
└── examples/
    └── landing-page-run/   (Example execution output)
```

## License

MIT License

## About

Built by Tharoon. Part of the "skill vault" local project.