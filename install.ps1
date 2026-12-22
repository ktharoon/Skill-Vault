# Skill Vault — One-line Windows Installer
# Usage: iwr -useb https://raw.githubusercontent.com/ktharoon/Skill-Vault/main/install.ps1 | iex

$ErrorActionPreference = "Stop"

Write-Host "=== Skill Vault Installer ===" -ForegroundColor Cyan

# Check Python
$pythonCmd = "python"
if (-not (Get-Command $pythonCmd -ErrorAction SilentlyContinue)) {
    $pythonCmd = "py"
    if (-not (Get-Command $pythonCmd -ErrorAction SilentlyContinue)) {
        Write-Host "Python not found. Please install Python 3.8+ from https://python.org" -ForegroundColor Red
        exit 1
    }
}

Write-Host "Python found: $pythonCmd" -ForegroundColor Green

# Install dependencies
Write-Host "Installing dependencies..." -ForegroundColor Cyan
& $pythonCmd -m pip install -r requirements.txt

if ($LASTEXITCODE -ne 0) {
    Write-Host "Failed to install dependencies" -ForegroundColor Red
    exit 1
}

# Setup skills index
$skillsPath = "C:\Users\Tharoon\Downloads\skills"
if (Test-Path $skillsPath) {
    Write-Host "Found skills folder: $skillsPath" -ForegroundColor Green
    & $pythonCmd -m vault.indexer --skills-root $skillsPath
} else {
    Write-Host "Skills folder not found at $skillsPath - you can run setup later" -ForegroundColor Yellow
}

# Build connection graph
Write-Host "Building connection graph..." -ForegroundColor Cyan
& $pythonCmd -m vault.linker

Write-Host ""
Write-Host "=== Skill Vault Installed ===" -ForegroundColor Green
Write-Host "Run: skill-vault serve" -ForegroundColor Cyan
Write-Host "Then connect Claude Desktop via MCP (see INTEGRATE.md)" -ForegroundColor Cyan
Write-Host "Dashboard: http://localhost:8000 (visualizer/index.html)" -ForegroundColor Cyan