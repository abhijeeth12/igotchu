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

    $Commands = @("igc-audit", "igc-init", "igc-plan", "igc-review", "igc-security", "igc-seo", "igc-tests")
    $LegacyCommands = @("architecture", "audit", "context", "dashboard", "explain", "hard-audit", "init", "plan", "production-check", "review", "security", "security-audit", "seo-audit", "tests")

    function Test-PathOrLink([string]$P) {
        if (-not $P) { return $false }
        return ($null -ne (Get-Item -LiteralPath $P -Force -ErrorAction SilentlyContinue))
    }

    function Remove-PathSafe([string]$P) {
        $entry = Get-Item -LiteralPath $P -Force -ErrorAction SilentlyContinue
        if ($null -eq $entry) { return }
        if ($entry.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            if ($entry.PSIsContainer) {
                [System.IO.Directory]::Delete($P, $false)
            } else {
                [System.IO.File]::Delete($P)
            }
        } else {
            Remove-Item -LiteralPath $P -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    function New-SafeDirectoryLink([string]$LinkPath, [string]$TargetPath) {
        $ResolvedTarget = [System.IO.Path]::GetFullPath($TargetPath)
        try {
            New-Item -ItemType SymbolicLink -Path $LinkPath -Target $ResolvedTarget -ErrorAction Stop | Out-Null
        } catch {
            if ([System.Environment]::OSVersion.Platform -eq [System.PlatformID]::Win32NT) {
                Write-Host "SymbolicLink requires elevated privilege; falling back to directory junction at $LinkPath" -ForegroundColor DarkCyan
                New-Item -ItemType Junction -Path $LinkPath -Target $ResolvedTarget -ErrorAction Stop | Out-Null
            } else {
                throw
            }
        }
    }

    $ProcessedBases = @{}
    $BackupSeq = 0
    $TxBackups = @()
    $TxCommitted = $false
    $LastDest = $null

    foreach ($CurrentAgent in $TargetAgents) {
        $Base = Get-AgentBaseDir $CurrentAgent $Scope $Project
        if (-not $Base) { continue }
        $NormBase = [System.IO.Path]::GetFullPath($Base).ToLowerInvariant()
        if ($ProcessedBases.ContainsKey($NormBase)) {
            Write-Host "`n--> Skipping $CurrentAgent ($Scope scope): $Base already updated in this run." -ForegroundColor Gray
            continue
        }
        $ProcessedBases[$NormBase] = $true
        $Dest = Join-Path $Base "igotchu"

        Write-Host "`n--> Installing for $CurrentAgent ($Scope scope) to $Dest..." -ForegroundColor Cyan

        if ($DryRun) {
            if (Test-PathOrLink $Dest) {
                Write-Host "$Dest exists (would back up safely)." -ForegroundColor Yellow
            }
            Write-Host "(Dry run: nothing written)" -ForegroundColor Yellow
            continue
        }

        $CoreOp = $null
        if (Test-PathOrLink $Dest) {
            if (-not $Force) {
                Write-Host "$Dest already exists. Backing up..." -ForegroundColor Yellow
            }
            $Timestamp = Get-Date -Format "yyyyMMddHHmmss"
            $ParentBase = Split-Path $Base -Parent
            $BackupDir = Join-Path $ParentBase "backups"
            if (-not (Test-Path $BackupDir)) {
                New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
            }
            do {
                $BackupSeq++
                $Backup = Join-Path $BackupDir "igotchu-bak-$Timestamp-$PID-$BackupSeq"
            } while (Test-PathOrLink $Backup)
            Move-Item -LiteralPath $Dest -Destination $Backup -Force
            $CoreOp = [PSCustomObject]@{ Dest = $Dest; Bak = $Backup; Written = $false }
            $TxBackups += $CoreOp
        }

        if (-not (Test-Path $Base)) {
            New-Item -ItemType Directory -Path $Base -Force | Out-Null
        }

        if ($null -eq $CoreOp) {
            $CoreOp = [PSCustomObject]@{ Dest = $Dest; Bak = $null; Written = $true }
            $TxBackups += $CoreOp
        } else {
            $CoreOp.Written = $true
        }

        if ($Link) {
            New-SafeDirectoryLink $Dest $Src
        } else {
            Copy-Item -Path $Src -Destination $Dest -Recurse -Force
            Get-ChildItem -Path $Dest -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        }
        if (-not (Test-Path (Join-Path $Dest "SKILL.md"))) {
            throw "Verification failed: $Dest\SKILL.md missing after install."
        }
        $LastDest = $Dest

        if (-not $CoreOnly) {
            Write-Host "Installing command wrappers ($($Commands -join ', '))..." -ForegroundColor Gray
            foreach ($Cmd in $Commands) {
                $CmdSrc = Join-Path $ScriptDir "skills\$Cmd"
                $CmdDest = Join-Path $Base $Cmd
                if (Test-Path (Join-Path $CmdSrc "SKILL.md")) {
                    $CmdOp = $null
                    if (Test-PathOrLink $CmdDest) {
                        $Timestamp = Get-Date -Format "yyyyMMddHHmmss"
                        $ParentBase = Split-Path $Base -Parent
                        $BackupDir = Join-Path $ParentBase "backups"
                        if (-not (Test-Path $BackupDir)) {
                            New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
                        }
                        do {
                            $BackupSeq++
                            $CmdBak = Join-Path $BackupDir "cmd-bak-$Timestamp-$PID-$BackupSeq-$Cmd"
                        } while (Test-PathOrLink $CmdBak)
                        Move-Item -LiteralPath $CmdDest -Destination $CmdBak -Force
                        $CmdOp = [PSCustomObject]@{ Dest = $CmdDest; Bak = $CmdBak; Written = $false }
                        $TxBackups += $CmdOp
                    }
                    if ($null -eq $CmdOp) {
                        $CmdOp = [PSCustomObject]@{ Dest = $CmdDest; Bak = $null; Written = $true }
                        $TxBackups += $CmdOp
                    } else {
                        $CmdOp.Written = $true
                    }
                    if ($Link) {
                        New-SafeDirectoryLink $CmdDest $CmdSrc
                    } else {
                        Copy-Item -Path $CmdSrc -Destination $CmdDest -Recurse -Force
                    }
                    if (-not (Test-Path (Join-Path $CmdDest "SKILL.md"))) {
                        throw "Verification failed: $CmdDest\SKILL.md missing after install."
                    }
                }
            }
            foreach ($LegacyCmd in $LegacyCommands) {
                $LegacyDest = Join-Path $Base $LegacyCmd
                $LegacySkillMd = Join-Path $LegacyDest "SKILL.md"
                if (Test-Path $LegacySkillMd) {
                    $LegacyContent = Get-Content -LiteralPath $LegacySkillMd -Raw -ErrorAction SilentlyContinue
                    if ($LegacyContent -and $LegacyContent.Contains("skills/igotchu")) {
                        $Timestamp = Get-Date -Format "yyyyMMddHHmmss"
                        $ParentBase = Split-Path $Base -Parent
                        $BackupDir = Join-Path $ParentBase "backups"
                        if (-not (Test-Path $BackupDir)) {
                            New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
                        }
                        do {
                            $BackupSeq++
                            $LegacyBak = Join-Path $BackupDir "legacy-cmd-bak-$Timestamp-$PID-$BackupSeq-$LegacyCmd"
                        } while (Test-PathOrLink $LegacyBak)
                        Move-Item -LiteralPath $LegacyDest -Destination $LegacyBak -Force
                        $TxBackups += [PSCustomObject]@{ Dest = $LegacyDest; Bak = $LegacyBak; Written = $false }
                    }
                }
            }
        }

        Write-Host "Installed Igotchu for $($CurrentAgent)." -ForegroundColor Green
    }

    # Run self-check
    if (-not $DryRun) {
        $ValidateScript = if ($LastDest -and (Test-Path (Join-Path $LastDest "scripts\igc.py"))) { Join-Path $LastDest "scripts\igc.py" } else { Join-Path $Src "scripts\igc.py" }
        if (-not (Test-Path $ValidateScript)) {
            throw "Self-check failed: catalog script missing at $ValidateScript"
        }
        $PyCmd = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } elseif (Get-Command python3 -ErrorAction SilentlyContinue) { "python3" } else { $null }
        if ($PyCmd) {
            & $PyCmd $ValidateScript validate --catalog | Out-Null
            if ($LASTEXITCODE -ne 0) {
                throw "Self-check failed: Catalog validation exited with code $LASTEXITCODE"
            }
            Write-Host "`nSelf-check passed: Catalog verified." -ForegroundColor Green
        }
    }
    $TxCommitted = $true

    Write-Host "`nNext steps in your AI coding assistant:" -ForegroundColor White
    Write-Host "  1. Type /igc-init to establish the repository baseline." -ForegroundColor Cyan
    Write-Host "  2. Type /igc-audit, /igc-security, or /igc-seo to run an evidence-gated audit." -ForegroundColor Cyan
}
finally {
    $RollbackFailed = $false
    if (-not $TxCommitted -and $TxBackups.Count -gt 0) {
        Write-Warning "Installation failed; rolling back previous installations..."
        $RollbackFailures = @()
        for ($idx = $TxBackups.Count - 1; $idx -ge 0; $idx--) {
            $item = $TxBackups[$idx]
            if ($item.Written) {
                try {
                    Remove-PathSafe $item.Dest
                    if (Test-PathOrLink $item.Dest) {
                        $RollbackFailures += "Could not remove partial destination $($item.Dest) (backup preserved at $($item.Bak))"
                        continue
                    }
                } catch {
                    $RollbackFailures += "Could not remove partial destination $($item.Dest): $($_.Exception.Message) (backup preserved at $($item.Bak))"
                    continue
                }
            }
            if ($item.Bak -and (Test-PathOrLink $item.Bak)) {
                try {
                    $parentDir = Split-Path $item.Dest -Parent
                    if (-not (Test-Path $parentDir)) {
                        New-Item -ItemType Directory -Path $parentDir -Force | Out-Null
                    }
                    Move-Item -LiteralPath $item.Bak -Destination $item.Dest -Force -ErrorAction Stop
                } catch {
                    $RollbackFailures += "Could not restore $($item.Dest) from backup $($item.Bak): $($_.Exception.Message)"
                }
            }
        }
        if ($RollbackFailures.Count -gt 0) {
            $RollbackFailed = $true
            foreach ($msg in $RollbackFailures) {
                Write-Error $msg -ErrorAction Continue
            }
        }
    }
    if ($CleanUpTemp -and $TempExtractDir -and (Test-Path $TempExtractDir)) {
        Remove-Item -Path $TempExtractDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($RollbackFailed) {
        exit 1
    }
}
