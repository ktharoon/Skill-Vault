# Skill Vault Dashboard (Next.js)

Modern React dashboard for the Skill Vault orchestrator. Replaces the raw HTML visualizer with a Next.js interface.

## Install

```bash
cd dashboard
npm install
```

## Run

```bash
npm run dev
```

Open http://localhost:3000

## Requirements

- FastAPI gateway running on `http://localhost:8000`
- Make sure FastAPI CORS allows `localhost:3000`

## Features

- **3D Skill Network** — Three.js network view of all skills as nodes with connections
- **Skill List** — Browse all indexed skills with categories
- **Run Monitor** — View execution history and status
- **Run Controls** — Trigger skill chains from the UI
- **WebSocket Status** — Live connection status to the gateway
- **Live Updates** — Node status changes in real-time via WebSocket

## API Endpoints Used

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/skills` | GET | List all indexed skills |
| `/graph` | GET | Get nodes + edges for 3D visualization |
| `/runs` | GET | List execution runs |
| `/run` | POST | Execute a skill chain |
| `/ws` | WebSocket | Live execution status updates |

## Tech Stack

- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- Three.js
- Framer Motion
- Lucide React
