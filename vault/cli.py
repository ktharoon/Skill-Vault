"""Command-line entry point for Skill Vault."""

import sys
import subprocess
import os
import json
from pathlib import Path


# ---------------------------------------------------------------------------
# Auto-detection & config
# ---------------------------------------------------------------------------

CONFIG_DIR = Path.home() / ".skill-vault"
CONFIG_FILE = CONFIG_DIR / "config.json"

# Common skill folder locations to check (in order)
SKILL_LOCATIONS = [
    Path.home() / "Downloads" / "skills",
    Path.home() / ".claude" / "skills",
    Path.home() / "Documents" / "skills",
    Path.home() / "Desktop" / "skills",
    Path.home() / ".skill-vault" / "skills",
]


def load_config() -> dict:
    """Load vault config from ~/.skill-vault/config.json."""
    try:
        if CONFIG_FILE.is_file():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def save_config(skills_path: str, workspace_path: str):
    """Save user's chosen paths to config file."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {
                "skills_path": str(skills_path),
                "workspace_path": str(workspace_path),
            },
            f,
            indent=2,
        )


def auto_detect_skills_path() -> str | None:
    """Find the skills folder by checking env vars, config file, then common locations."""
    # 1. Environment variable (highest priority)
    env_path = os.environ.get("SKILLS_PATH")
    if env_path and os.path.isdir(env_path):
        return env_path

    # 2. Saved config file
    config = load_config()
    saved = config.get("skills_path")
    if saved and os.path.isdir(saved):
        return saved

    # 3. Auto-detect common locations
    for path in SKILL_LOCATIONS:
        if path.is_dir():
            return str(path)

    return None


def prompt_skills_path() -> str:
    """Ask the user for the skills folder path, with auto-detect fallback."""
    detected = auto_detect_skills_path()

    if detected:
        print(f"\n🔍 Auto-detected skills folder: {detected}")
        answer = input("Use this location? [Y/n]: ").strip().lower()
        if answer != "n":
            return detected

    while True:
        path = input("\nEnter path to your skills folder: ").strip()
        if not path:
            print("❌ Path cannot be empty. Try again.")
            continue
        p = Path(path)
        if p.is_dir():
            return str(path)
        # Create it if it doesn't exist
        try:
            p.mkdir(parents=True, exist_ok=True)
            print(f"✅ Created folder: {p}")
            return str(p)
        except Exception as e:
            print(f"❌ Cannot create folder: {e}")
            print("   Try again.")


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


# ---------------------------------------------------------------------------
# CLI commands
# ---------------------------------------------------------------------------

def cmd_quickstart(argv):
    """Full setup + start gateway."""
    args = _parse_args(argv)
    skills_path = args.get("skills-path")
    if not skills_path:
        skills_path = prompt_skills_path()
    workspace_path = args.get("workspace-path") or str(Path.home() / ".skill-vault")
    save_config(skills_path, workspace_path)

    # Set environment variable so server process can find skills
    os.environ["SKILLS_PATH"] = skills_path

    # Output paths for index and links
    index_output = str(Path(skills_path) / "skills-index.json")
    links_output = str(Path(skills_path) / "skills-links.json")

    print("=" * 60)
    print("Skill Vault - Quick Start")
    print("=" * 60)

    # Step 1: Setup
    output = str(Path(skills_path) / "skills-index.json")
    print("\n[1/3] Setting up skill index...")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "vault.indexer",
            "--skills-root",
            skills_path,
            "--output",
            index_output,
        ]
    )

    # Step 2: Link
    print("\n[2/3] Building connection graph...")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "vault.linker",
            "--skills-root",
            skills_path,
            "--index",
            index_output,
            "--output",
            links_output,
        ]
    )

    # Step 3: Serve
    print("\n[3/3] Starting gateway...")
    port = args.get("port", "8000")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "vault.server:app",
            "--host",
            "0.0.0.0",
            "--port",
            port,
        ]
    )


def cmd_setup(argv):
    """Scan skills folder and generate index."""
    args = _parse_args(argv)
    skills_path = args.get("skills-path")
    if not skills_path:
        skills_path = prompt_skills_path()
    save_config(
        skills_path,
        args.get("workspace-path") or str(Path.home() / ".skill-vault"),
    )

    output = args.get("output", str(Path(skills_path) / "skills-index.json"))
    subprocess.run(
        [
            sys.executable,
            "-m",
            "vault.indexer",
            "--skills-root",
            skills_path,
            "--output",
            output,
        ]
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "vault.linker",
            "--skills-root",
            skills_path,
            "--index",
            output,
            "--output",
            str(Path(skills_path) / "skills-links.json"),
        ]
    )


def cmd_serve(argv):
    """Start the FastAPI gateway."""
    args = _parse_args(argv)
    skills_path = args.get("skills-path")
    if not skills_path:
        config = load_config()
        skills_path = config.get("skills_path")
    if skills_path:
        os.environ["SKILLS_PATH"] = skills_path
    port = args.get("port", "8000")
    subprocess.run(
        [sys.executable, "-m", "uvicorn", "vault.server:app", "--host", "0.0.0.0", "--port", port]
    )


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
    skills_path = args.get("skills-path")
    if not skills_path:
        config = load_config()
        skills_path = config.get("skills_path") or prompt_skills_path()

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
    skills_path = positional[1] if len(positional) > 1 else None
    if not skills_path:
        config = load_config()
        skills_path = config.get("skills_path") or prompt_skills_path()

    try:
        skill_id = import_skill_pack(skill_pack_path, skills_path)
        print(f"Imported skill '{skill_id}' into: {skills_path}")
    except Exception as e:
        print(f"Import failed: {e}")
        sys.exit(1)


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


if __name__ == "__main__":
    main()