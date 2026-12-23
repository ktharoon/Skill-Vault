"""Command-line entry point for Skill Vault."""

import sys
import subprocess
import os
from pathlib import Path


def main():
    """Main CLI entry point."""
    if len(sys.argv) < 2:
        print("Skill Vault - Local AI Skill Orchestrator")
        print("")
        print("Usage:")
        print("  skill-vault quickstart [--skills-path PATH]")
        print("  skill-vault setup --skills-path PATH")
        print("  skill-vault serve [--port PORT]")
        print("  skill-vault mcp")
        print("  skill-vault status")
        print("  skill-vault pack-export <skill_id> <output_path>")
        print("  skill-vault pack-import <skill_pack_path>")
        print("")
        print("Commands:")
        print("  quickstart    Full setup + start gateway (recommended)")
        print("  setup         Scan skills folder and generate index")
        print("  serve         Start the FastAPI gateway")
        print("  mcp           Run as MCP server for Claude Desktop")
        print("  status        Check gateway status")
        print("  pack-export   Export a skill to a .skillpack file")
        print("  pack-import   Import a .skillpack file into skills folder")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "quickstart":
        cmd_quickstart(sys.argv[2:])
    elif command == "setup":
        cmd_setup(sys.argv[2:])
    elif command == "serve":
        cmd_serve(sys.argv[2:])
    elif command == "mcp":
        cmd_mcp(sys.argv[2:])
    elif command == "status":
        cmd_status(sys.argv[2:])
    elif command == "pack-export":
        cmd_pack_export(sys.argv[2:])
    elif command == "pack-import":
        cmd_pack_import(sys.argv[2:])
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


def _parse_args(argv):
    """Simple argument parser for common flags."""
    args = {}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg.startswith("--"):
            key = arg[2:]
            if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                args[key] = argv[i + 1]
                i += 2
            else:
                args[key] = True
                i += 1
        else:
            i += 1
    return args


def cmd_quickstart(argv):
    """Full setup + start gateway."""
    args = _parse_args(argv)
    skills_path = args.get("skills-path", "C:\\Users\\Tharoon\\Downloads\\skills")

    print("=" * 60)
    print("Skill Vault - Quick Start")
    print("=" * 60)

    # Step 1: Setup
    print("\n[1/3] Setting up skill index...")
    subprocess.run([sys.executable, "-m", "vault.indexer", "--skills-root", skills_path])

    # Step 2: Link
    print("\n[2/3] Building connection graph...")
    subprocess.run([sys.executable, "-m", "vault.linker"])

    # Step 3: Serve
    print("\n[3/3] Starting gateway...")
    port = args.get("port", "8000")
    subprocess.run([sys.executable, "-m", "uvicorn", "vault.server:app", "--host", "0.0.0.0", "--port", port])


def cmd_setup(argv):
    """Scan skills folder and generate index."""
    args = _parse_args(argv)
    skills_path = args.get("skills-path", "C:\\Users\\Tharoon\\Downloads\\skills")
    output = args.get("output", "C:\\Users\\Tharoon\\Downloads\\skills-index.json")

    subprocess.run([sys.executable, "-m", "vault.indexer", "--skills-root", skills_path, "--output", output])


def cmd_serve(argv):
    """Start the FastAPI gateway."""
    args = _parse_args(argv)
    port = args.get("port", "8000")
    subprocess.run([sys.executable, "-m", "uvicorn", "vault.server:app", "--host", "0.0.0.0", "--port", port])


def cmd_mcp(argv):
    """Run as MCP server for Claude Desktop (stdio transport)."""
    from vault.mcp_server import run
    run()


def cmd_status(argv):
    """Check gateway status."""
    import urllib.request
    import json

    port = "8000"
    try:
        with urllib.request.urlopen(f"http://localhost:{port}/status", timeout=5) as resp:
            data = json.loads(resp.read().decode())
            print(f"Gateway status: {data.get('status', 'unknown')}")
            print(f"Skills loaded: {data.get('skills_loaded', 'unknown')}")
    except Exception as e:
        print(f"Gateway not running or unreachable: {e}")
        print("Start it with: skill-vault serve")


def cmd_pack_export(argv):
    """Export a skill to a .skillpack file."""
    from vault.skill_pack import export_skill_pack

    args = _parse_args(argv)
    skills_path = args.get("skills-path", "C:\\Users\\Tharoon\\Downloads\\skills")

    # Positional args: <skill_id> [output_path]
    positional = [a for a in argv if not a.startswith("--")]
    if len(positional) < 1:
        print("Usage: skill-vault pack-export <skill_id> [output_path]")
        sys.exit(1)

    skill_id = positional[0]
    output_path = positional[1] if len(positional) > 1 else None

    try:
        out = export_skill_pack(skill_id, skills_path, output_path)
        print(f"Exported skill '{skill_id}' to: {out}")
    except Exception as e:
        print(f"Export failed: {e}")
        sys.exit(1)


def cmd_pack_import(argv):
    """Import a .skillpack file into the skills folder."""
    from vault.skill_pack import import_skill_pack

    args = _parse_args(argv)

    # Positional args: <skill_pack_path> [skills_path]
    positional = [a for a in argv if not a.startswith("--")]
    if len(positional) < 1:
        print("Usage: skill-vault pack-import <skill_pack_path> [skills_path]")
        sys.exit(1)

    skill_pack_path = positional[0]
    skills_path = positional[1] if len(positional) > 1 else "C:\\Users\\Tharoon\\Downloads\\skills"

    try:
        skill_id = import_skill_pack(skill_pack_path, skills_path)
        print(f"Imported skill '{skill_id}' into: {skills_path}")
    except Exception as e:
        print(f"Import failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()