"""One place that decides where Skill Vault reads and writes."""

import json
import os
from pathlib import Path


def _config() -> dict:
    try:
        with open(Path.home() / ".skill-vault" / "config.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def skills_path() -> Path:
    return Path(os.environ.get("SKILLS_PATH")
                or _config().get("skills_path")
                or Path.home() / "Downloads" / "skills")


def workspace_path() -> Path:
    return Path(os.environ.get("VAULT_WORKSPACE")
                or _config().get("workspace_path")
                or Path.home() / ".skill-vault")
