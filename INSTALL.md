# Installation

## Option 1: pip (recommended)

```bash
pip install skill-vault
skill-vault quickstart --skills-path "C:\Users\Tharoon\Downloads\skills"
skill-vault serve
```

## Option 2: PowerShell one-liner (Windows)

```powershell
iwr -useb https://raw.githubusercontent.com/ktharoon/Skill-Vault/main/install.ps1 | iex
```

## Option 3: Manual from source

```bash
git clone https://github.com/ktharoon/Skill-Vault.git
cd Skill-Vault
pip install -r requirements.txt
python -m vault.cli setup --skills-path "C:\Users\Tharoon\Downloads\skills"
python -m vault.cli serve
```

## Requirements

- Python 3.8+
- FastAPI
- uvicorn
- Three.js (for visualizer, served via CDN)

## Verify Installation

```bash
skill-vault --help
# Should show available commands: quickstart, setup, serve, status
```

Open http://localhost:8000/docs to see the API documentation.