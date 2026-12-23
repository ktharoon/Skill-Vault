# Build & Publish Instructions

## Prerequisites

```bash
pip install build twine wheel
```

## Build the package

```bash
# From the Skill-Vault project root
python -m build --wheel
```

This creates `dist/skill_vault-0.1.0-py3-none-any.whl` (and optionally a sdist).

## Publish to Test PyPI (recommended first)

```bash
python -m twine upload --repository testpypi dist/*
```

Install from Test PyPI to verify:

```bash
pip install --index-url https://test.pypi.org/simple/ skill-vault
```

## Publish to Production PyPI

```bash
python -m twine upload dist/*
```

Install from PyPI:

```bash
pip install skill-vault
```

## Configure credentials

Create `~/.pypirc` (or `%USERPROFILE%\.pypirc` on Windows) from `.pypirc.example`:

```ini
[pypi]
username = __token__
password = pypi-AgEIcHlwaS5vcmc...

[testpypi]
username = __token__
password = pypi-AgEIcHlwaS5vcmc...
```

Replace the password value with your actual PyPI API token. Generate tokens at:
- https://pypi.org/manage/account/token/
- https://test.pypi.org/manage/account/token/

## Run tests locally

```bash
pip install -e .[dev]
python -m pytest tests/ -v
```

## Project layout

```
Skill-Vault/
├── pyproject.toml          # Package metadata & build config
├── setup.py                # Legacy setup (compat)
├── vault/                  # Package source
│   ├── __init__.py
│   ├── cli.py
│   ├── indexer.py
│   ├── linker.py
│   ├── selector.py
│   ├── orchestrator.py
│   ├── memory.py
│   ├── learning.py
│   ├── mcp_server.py
│   ├── skill_pack.py
│   └── server.py
├── tests/
│   ├── test_indexer.py
│   ├── test_selector.py
│   └── test_linker.py
├── visualizer/
│   └── index.html
├── examples/
│   └── sample-clean-skill.skillpack
├── install.ps1             # Windows one-liner installer
├── README.md
├── RELEASE_NOTES.md
├── requirements.txt
└── .gitignore
```
