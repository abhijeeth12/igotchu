# Install the portable Engineering Guardian skill on Windows.
# Copies (or symlinks) skills/engineering-guardian into the target AI coding environment's skill directory.
# Supported agents: claude, cursor, codex, agents, antigravity, copilot, gemini, opencode.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("claude", "cursor", "codex", "agents", "antigravity", "copilot", "gemini", "opencode")]
    [string]$Agent,

    [ValidateSet("user", "project")]
    [string]$Scope = "user",

    [string]$Project = (Get-Location).Path,

    [switch]$Link,
    [switch]$Force,
    [switch]$DryRun,
    [switch]$CoreOnly
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Src = Join-Path $ScriptDir "skills\engineering-guardian"

if (-not (Test-Path (Join-Path $Src "SKILL.md"))) {
    Write-Error "Cannot find $Src\SKILL.md"
    exit 1
}

$HomeDir = [Environment]::GetFolderPath("UserProfile")

switch ("$Agent`:$Scope") {
    "claude:user"        { $Base = Join-Path $HomeDir ".claude\skills" }
    "claude:project"     { $Base = Join-Path $Project ".claude\skills" }
    "cursor:user"        { $Base = Join-Path $HomeDir ".cursor\skills" }
    "cursor:project"     { $Base = Join-Path $Project ".cursor\skills" }
    "agents:user"        { $Base = Join-Path $HomeDir ".agents\skills" }
    "agents:project"     { $Base = Join-Path $Project ".agents\skills" }
    "codex:user"         { $Base = Join-Path $HomeDir ".agents\skills" }
    "codex:project"      { $Base = Join-Path $Project ".agents\skills" }
    "antigravity:user"   { $Base = Join-Path $HomeDir ".gemini\config\skills" }
    "antigravity:project"{ $Base = Join-Path $Project ".agents\skills" }
    "copilot:user"       { $Base = Join-Path $HomeDir ".copilot\skills" }
    "copilot:project"    { $Base = Join-Path $Project ".github\skills" }
    "gemini:user"        { $Base = Join-Path $HomeDir ".gemini\skills" }
    "gemini:project"     { $Base = Join-Path $Project ".gemini\skills" }
    "opencode:user"      { $Base = Join-Path $HomeDir ".config\opencode\skills" }
    "opencode:project"   { $Base = Join-Path $Project ".opencode\skills" }
    Default              { Write-Error "Unsupported Agent/Scope: $Agent / $Scope"; exit 2 }
}

$Dest = Join-Path $Base "engineering-guardian"

if (Test-Path $Dest) {
    if (-not $Force) {
        Write-Error "$Dest already exists. Re-run with -Force to replace it."
        exit 1
    }
    $Timestamp = Get-Date -Format "yyyyMMddHHmmss"
    $ParentBase = Split-Path $Base -Parent
    $BackupDir = Join-Path $ParentBase "backups"
    if (-not (Test-Path $BackupDir)) {
        New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    }
    $Backup = Join-Path $BackupDir "engineering-guardian-bak-$Timestamp"
    Write-Host "Backing up existing $Dest -> $Backup"
    if (-not $DryRun) {
        Move-Item -Path $Dest -Destination $Backup
    }
}

Write-Host "Installing Engineering Guardian to $Dest..."

if ($DryRun) {
    Write-Host "(Dry run: nothing written)"
    exit 0
}

if (-not (Test-Path $Base)) {
    New-Item -ItemType Directory -Path $Base -Force | Out-Null
}

if ($Link) {
    New-Item -ItemType SymbolicLink -Path $Dest -Target $Src | Out-Null
} else {
    Copy-Item -Path $Src -Destination $Dest -Recurse -Force
    # Clean __pycache__ in destination
    Get-ChildItem -Path $Dest -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
}

$Commands = @("architecture", "audit", "context", "explain", "hard-audit", "init", "plan", "production-check", "review", "security", "security-audit", "tests")

if (-not $CoreOnly) {
    Write-Host "Installing command skill wrappers ($($Commands -join ', '))..."
    foreach ($Cmd in $Commands) {
        $CmdSrc = Join-Path $ScriptDir "skills\$Cmd"
        $CmdDest = Join-Path $Base $Cmd
        if (Test-Path (Join-Path $CmdSrc "SKILL.md")) {
            if (Test-Path $CmdDest) {
                Remove-Item -Path $CmdDest -Recurse -Force
            }
            if ($Link) {
                New-Item -ItemType SymbolicLink -Path $CmdDest -Target $CmdSrc | Out-Null
            } else {
                Copy-Item -Path $CmdSrc -Destination $CmdDest -Recurse -Force
            }
        }
    }
}

$ValidateScript = Join-Path $Dest "scripts\eg.py"
& python $ValidateScript validate --catalog | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "Self-check passed: Catalog is valid."
} else {
    Write-Warning "Self-check warning: Validation reported issues."
}

Write-Host @"

Engineering Guardian installed successfully!
Available slash commands in Antigravity / Agent environments:
- /engineering-guardian : Main engineering assurance skill
- /hard-audit           : Stricter audit (depth=hard)
- /audit                : Production-readiness audit (standard)
- /security-audit       : Security and supply-chain audit
- /production-check     : Release-readiness checks
- /architecture         : Architecture review & ADR drafting
- /review               : Diff and PR review
- /plan                 : Implementation & risk planning
- /tests                : Verification & test plan review
- /security             : Security checklist review
- /init                 : Establish project engineering baseline
- /explain              : Architecture & decisions explanation
"@
