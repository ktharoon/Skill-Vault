# Architecture

## Design Decisions

### Vault orchestrates, Claude conducts

The vault is the brain — it holds the skill index, connection graph, session context, blackboard, selection logic, and execution state. Claude (the AI agent) is the hands — it reads `SKILL.md`, invokes skills via the Skill tool, reads/writes to the blackboard, and reports results back.

### Skills come from the user's local setup

The vault scans whatever skill folders the user points it at. There is no built-in skill library — 271 is just the current count. Users can add new skills anytime by dropping a folder with a `SKILL.md` into their skills directory.

### Bidirectional connections

If Skill A references Skill B, Skill B automatically shows "referenced by A." Connections carry relationship types: `references`, `depends-on`, `similar-to`, `part-of`, and their reverses.

### Shared blackboard

Skills communicate through `context.json` (shared key-value state) and `events.jsonl` (append-only event log). Skills emit events when they complete; other skills listen and auto-trigger.

## Data Flow

```
User Task
  → Interview (Phase 3)
  → Skill Selection + Dependency Resolution (Phase 3)
  → Execution Order (topological sort) (Phase 4)
  → Agent invokes Skill 1 via Skill Tool (Phase 4)
  → Output written to context.json (Phase 4/5)
  → Event emitted: skill_completed (Phase 4)
  → Listening skills auto-trigger (Phase 4)
  → Session persisted to vault-workspace/sessions/ (Phase 5)
  → Skill usage stats updated (Phase 6)
  → Chain re-ranked for next time (Phase 6)
```

## File Locations

| File | Purpose |
|------|---------|
| `skills-index.json` | All 271+ skills with metadata, categories, tags |
| `skills-links.json` | 2,488+ bidirectional connections |
| `selection-chain.json` | Selected skill chain for a task |
| `vault-workspace/context.json` | Shared blackboard state |
| `vault-workspace/events.jsonl` | Append-only event log |
| `vault-workspace/runs/<run-id>/` | Per-run execution history |
| `vault-workspace/sessions/<run-id>/` | Session store with feedback |
| `vault-workspace/learning.json` | Heuristic learning data |
| `vault-workspace/skill-stats.json` | Per-skill usage statistics |

## Extension Points

- Add new skills: Drop a folder with `SKILL.md` into your skills directory
- Manual link overrides: Edit `skills-links.json` directly
- Custom categories: Add `category:` field to `SKILL.md` frontmatter
- Agent integration: Connect via MCP server or REST API