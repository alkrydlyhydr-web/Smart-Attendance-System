# auto-sync.ps1 — commit and push local changes to GitHub automatically.
# Usage: .\scripts\auto-sync.ps1 [-NoPush]
param(
    [switch]$NoPush
)

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

# Run from project root (parent of scripts/)
$root = Split-Path -Path $PSScriptRoot -Parent
Set-Location -Path $root

Write-Host "Auto-sync: checking for changes in $root"

# Stage everything (respect .gitignore)
git add -A
$staged = git diff --cached --name-only
if (-not $staged) {
    Write-Host "Auto-sync: nothing to commit."
    exit 0
}

$branch = git rev-parse --abbrev-ref HEAD
if ($branch -ne 'main') {
    Write-Host "Auto-sync: current branch is '$branch' (only main is auto-synced)."
    exit 0
}

# Commit
git commit -m "auto-sync: update generated files ($(Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))"
if ($LASTEXITCODE -ne 0) { exit 1 }

if ($NoPush) {
    Write-Host "Auto-sync: committed (push skipped)."
    exit 0
}

git push origin main
if ($LASTEXITCODE -ne 0) {
    Write-Host "Auto-sync: push failed (check credentials)."
    exit 1
}
Write-Host "Auto-sync: pushed to origin/main"
