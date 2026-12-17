# Install the portable Igotchu skill on Windows.
# Copies (or symlinks) skills/igotchu into the target AI coding environment's skill directory.
# Supported agents: claude, cursor, codex, agents, antigravity, copilot, gemini, opencode, windsurf, devin, all.
#
# Supports both local and remote execution:
#   Local:  .\install.ps1 -Agent cursor
#   Remote: irm https://raw.githubusercontent.com/abhijeeth12/igotchu/main/install.ps1 | iex

[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidateSet("claude", "cursor", "codex", "agents", "antigravity", "copilot", "gemini", "opencode", "windsurf", "devin", "all", "")]
    [string]$Agent = "",

    [ValidateSet("user", "project")]
    [string]$Scope = "user",

    [string]$Project = (Get-Location).Path,

    [switch]$Link,
    [switch]$Force,
    [switch]$DryRun,
    [switch]$CoreOnly
)

$ErrorActionPreference = "Stop"
$HomeDir = [Environment]::GetFolderPath("UserProfile")

$CleanUpTemp = $false
$TempExtractDir = $null

try {
    # Resolve source directory
    $ScriptDir = ""
    if ($MyInvocation.MyCommand.Path) {
        $ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    }

    $Src = if ($ScriptDir) { Join-Path $ScriptDir "skills\igotchu" } else { "" }

    # If running remotely (irm | iex) or script directory lacks skills, download repository archive
    if (-not $ScriptDir -or -not (Test-Path (Join-Path $Src "SKILL.md"))) {
        Write-Host "Remote/standalone execution detected. Downloading latest Igotchu..." -ForegroundColor Cyan
        $ZipUrl = "https://github.com/abhijeeth12/igotchu/archive/refs/heads/main.zip"
        $TempZip = Join-Path $env:TEMP ("igc-main-" + (Get-Date -Format "yyyyMMddHHmmss") + ".zip")
        $TempExtractDir = Join-Path $env:TEMP ("igc-install-" + (Get-Date -Format "yyyyMMddHHmmss"))
        $CleanUpTemp = $true

        Invoke-WebRequest -Uri $ZipUrl -OutFile $TempZip -UseBasicParsing
        Expand-Archive -Path $TempZip -DestinationPath $TempExtractDir -Force
        Remove-Item -Path $TempZip -Force -ErrorAction SilentlyContinue

        $ScriptDir = Join-Path $TempExtractDir "igotchu-main"
        $Src = Join-Path $ScriptDir "skills\igotchu"
    }

    if (-not (Test-Path (Join-Path $Src "SKILL.md"))) {
        Write-Error "Cannot find $Src\SKILL.md"
        exit 1
    }

    # Supported Agent Directory Map
    function Get-AgentBaseDir([string]$A, [string]$S, [string]$P) {
        switch ("$A`:$S") {
            "claude:user"        { return Join-Path $HomeDir ".claude\skills" }
            "claude:project"     { return Join-Path $P ".claude\skills" }
            "cursor:user"        { return Join-Path $HomeDir ".cursor\skills" }
            "cursor:project"     { return Join-Path $P ".cursor\skills" }
            "agents:user"        { return Join-Path $HomeDir ".agents\skills" }
            "agents:project"     { return Join-Path $P ".agents\skills" }
            "codex:user"         { return Join-Path $HomeDir ".agents\skills" }
            "codex:project"      { return Join-Path $P ".agents\skills" }
            "antigravity:user"   { return Join-Path $HomeDir ".gemini\config\skills" }
            "antigravity:project"{ return Join-Path $P ".agents\skills" }
            "copilot:user"       { return Join-Path $HomeDir ".copilot\skills" }
            "copilot:project"    { return Join-Path $P ".github\skills" }
            "gemini:user"        { return Join-Path $HomeDir ".gemini\skills" }
            "gemini:project"     { return Join-Path $P ".gemini\skills" }
            "opencode:user"      { return Join-Path $HomeDir ".config\opencode\skills" }
            "opencode:project"   { return Join-Path $P ".opencode\skills" }
            "windsurf:user"      { return Join-Path $HomeDir ".agents\skills" }
            "windsurf:project"   { return Join-Path $P ".agents\skills" }
            "devin:user"         { return Join-Path $HomeDir ".config\devin\skills" }
            "devin:project"      { return Join-Path $P ".devin\skills" }
            Default              { return $null }
        }
    }

    # Target agent resolution / Auto-detection
    $TargetAgents = @()
    if ($Agent -eq "all") {
        $TargetAgents = @("cursor", "claude", "antigravity", "agents", "copilot", "gemini", "opencode", "windsurf", "devin")
    } elseif ($Agent) {
        $TargetAgents = @($Agent)
    } else {
        # Auto-detect installed agents on machine
        Write-Host "Auto-detecting installed AI coding assistants..." -ForegroundColor Gray
        if (Test-Path (Join-Path $HomeDir ".cursor")) { $TargetAgents += "cursor" }
        if (Test-Path (Join-Path $HomeDir ".claude")) { $TargetAgents += "claude" }
        if ((Test-Path (Join-Path $HomeDir ".gemini\config")) -or (Test-Path (Join-Path $HomeDir ".gemini\antigravity"))) { $TargetAgents += "antigravity" }
        if (Test-Path (Join-Path $HomeDir ".agents")) { $TargetAgents += "agents" }
        if (Test-Path (Join-Path $HomeDir ".copilot")) { $TargetAgents += "copilot" }
        if (Test-Path (Join-Path $HomeDir ".gemini")) { if (-not ($TargetAgents -contains "antigravity")) { $TargetAgents += "gemini" } }
        if (Test-Path (Join-Path $HomeDir ".config\opencode")) { $TargetAgents += "opencode" }
        if (Test-Path (Join-Path $HomeDir ".codeium\windsurf")) { $TargetAgents += "windsurf" }
        if ((Test-Path (Join-Path $HomeDir ".config\devin")) -or (Test-Path (Join-Path $HomeDir ".devin"))) { $TargetAgents += "devin" }

        # Deduplicate
        $TargetAgents = $TargetAgents | Select-Object -Unique

        if ($TargetAgents.Count -eq 0) {
            Write-Host "No specific agent directory detected. Defaulting to Universal Agent Standard (.agents\skills)." -ForegroundColor Yellow
            $TargetAgents = @("agents")
        } else {
            Write-Host "Detected: $($TargetAgents -join ', ')" -ForegroundColor Green
        }
    }

    $Commands = @("architecture", "audit", "context", "dashboard", "explain", "hard-audit", "init", "plan", "production-check", "review", "security", "security-audit", "tests")

    foreach ($CurrentAgent in $TargetAgents) {
        $Base = Get-AgentBaseDir $CurrentAgent $Scope $Project
        if (-not $Base) { continue }
        $Dest = Join-Path $Base "igotchu"

        Write-Host "`n--> Installing for $CurrentAgent ($Scope scope) to $Dest..." -ForegroundColor Cyan

        if (Test-Path $Dest) {
            if (-not $Force) {
                Write-Host "$Dest already exists. Backing up..." -ForegroundColor Yellow
            }
            $Timestamp = Get-Date -Format "yyyyMMddHHmmss"
            $ParentBase = Split-Path $Base -Parent
            $BackupDir = Join-Path $ParentBase "backups"
            if (-not (Test-Path $BackupDir)) {
                New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
            }
            $Backup = Join-Path $BackupDir "igotchu-bak-$Timestamp"
            if (-not $DryRun) {
                Move-Item -Path $Dest -Destination $Backup -Force
            }
        }

        if ($DryRun) {
            Write-Host "(Dry run: nothing written)" -ForegroundColor Yellow
            continue
        }

        if (-not (Test-Path $Base)) {
            New-Item -ItemType Directory -Path $Base -Force | Out-Null
        }

        if ($Link) {
            New-Item -ItemType SymbolicLink -Path $Dest -Target $Src | Out-Null
        } else {
            Copy-Item -Path $Src -Destination $Dest -Recurse -Force
            Get-ChildItem -Path $Dest -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        }

        if (-not $CoreOnly) {
            Write-Host "Installing command wrappers ($($Commands -join ', '))..." -ForegroundColor Gray
            foreach ($Cmd in $Commands) {
                $CmdSrc = Join-Path $ScriptDir "skills\$Cmd"
                $CmdDest = Join-Path $Base $Cmd
                if (Test-Path (Join-Path $CmdSrc "SKILL.md")) {
                    if (Test-Path $CmdDest) {
                        Remove-Item -Path $CmdDest -Recurse -Force -ErrorAction SilentlyContinue
                    }
                    if ($Link) {
                        New-Item -ItemType SymbolicLink -Path $CmdDest -Target $CmdSrc | Out-Null
                    } else {
                        Copy-Item -Path $CmdSrc -Destination $CmdDest -Recurse -Force
                    }
                }
            }
        }

        Write-Host "Installed Igotchu for $($CurrentAgent)." -ForegroundColor Green
    }

    # Run self-check
    $ValidateScript = Join-Path $Src "scripts\igc.py"
    if (Test-Path $ValidateScript) {
        $PyCmd = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } elseif (Get-Command python3 -ErrorAction SilentlyContinue) { "python3" } else { $null }
        if ($PyCmd) {
            & $PyCmd $ValidateScript validate --catalog | Out-Null
            if ($LASTEXITCODE -eq 0) {
                Write-Host "`nSelf-check passed: Catalog verified." -ForegroundColor Green
            }
        }
    }

    Write-Host "`nNext steps in your AI coding assistant:" -ForegroundColor White
    Write-Host "  1. Type /init to establish the repository baseline." -ForegroundColor Cyan
    Write-Host "  2. Type /hard-audit to perform an evidence-gated audit." -ForegroundColor Cyan
}
finally {
    if ($CleanUpTemp -and $TempExtractDir -and (Test-Path $TempExtractDir)) {
        Remove-Item -Path $TempExtractDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
