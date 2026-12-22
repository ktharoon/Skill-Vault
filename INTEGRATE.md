# Integration with AI Agents

## Claude Desktop (MCP)

Add the vault as an MCP server in your Claude Desktop config:

`%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "skill-vault": {
      "command": "python",
      "args": ["-m", "vault.cli", "mcp"],
      "env": {
        "SKILLS_PATH": "C:/Users/Tharoon/Downloads/skills",
        "VAULT_PORT": "8000"
      }
    }
  }
}
```

Restart Claude Desktop. You can now say:

> "Build a premium animated landing page."

Claude will interview you, select skills from your vault, and execute them.

## REST API

The vault runs on `http://localhost:8000`. Key endpoints:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/skills` | GET | List all indexed skills |
| `/interview` | POST | Start questionnaire flow |
| `/select` | POST | Select skill chain from answers |
| `/run` | POST | Execute a skill chain |
| `/graph` | GET | Get 3D visualization data (nodes, edges, status) |
| `/status` | GET | Check gateway health |

OpenAPI docs: `http://localhost:8000/docs`

## Custom GPTs / ChatGPT

Use the OpenAPI spec at `http://localhost:8000/openapi.json` as a GPT Action.

## Webhook Bridge

AI models can send webhooks to `http://localhost:8000/webhook` when they need skill orchestration.