<#
.SYNOPSIS
  Creates a practice Git repository whose two branches conflict on purpose (guide IN-002).

.DESCRIPTION
  Safe by design:
  - It only creates a NEW folder and refuses to run if the folder already exists.
  - It sets a repository-local identity (Practice User <practice@example.invalid>),
    so your global Git settings are not changed.
  - It sets merge.conflictStyle=zdiff3 only inside the lab repository, so conflict
    markers also show the common ancestor (base) text.

  Result:
    main                 : "Install: npm install --no-audit"
    docs/update-install  : "Install: npm ci" + new line "Test: npm test"
  Merging docs/update-install into main conflicts on the Install line.

.EXAMPLE
  .\New-ConflictLab.ps1 -Path "$env:TEMP\git-conflict-lab"
#>
param(
  [string]$Path = (Join-Path $env:TEMP ('git-conflict-lab-' + (Get-Date -Format 'yyyyMMdd-HHmmss')))
)

$ErrorActionPreference = 'Stop'

# Writes text with LF line endings. Set-Content in Windows PowerShell 5.1 writes CRLF, and
# 'git diff --check' then reports every changed line as trailing whitespace (seen in the first run).
function Write-LabFile([string]$Name, [string[]]$Lines) {
  $full = Join-Path (Get-Location).Path $Name
  [IO.File]::WriteAllText($full, (($Lines -join "`n") + "`n"), (New-Object System.Text.ASCIIEncoding))
}

function Invoke-LabGit {
  & git @args
  if ($LASTEXITCODE -ne 0) { throw ('git ' + ($args -join ' ') + ' failed with exit code ' + $LASTEXITCODE) }
}

if (Test-Path -LiteralPath $Path) { throw "Folder already exists: $Path . Choose a new -Path." }
New-Item -ItemType Directory -Path $Path | Out-Null
Push-Location -LiteralPath $Path
try {
  Invoke-LabGit init -q -b main
  Invoke-LabGit config user.name 'Practice User'
  Invoke-LabGit config user.email 'practice@example.invalid'
  Invoke-LabGit config merge.conflictStyle zdiff3
  Invoke-LabGit config core.autocrlf false

  Write-LabFile 'README.md' @('# Lab Project', 'Install: npm install', 'Run: npm start')
  Invoke-LabGit add README.md
  Invoke-LabGit commit -q -m 'base: README with install and run steps'

  Invoke-LabGit switch -q -c docs/update-install
  Write-LabFile 'README.md' @('# Lab Project', 'Install: npm ci', 'Run: npm start', 'Test: npm test')
  Invoke-LabGit commit -q -am 'docs: use npm ci and add a test step'

  Invoke-LabGit switch -q main
  Write-LabFile 'README.md' @('# Lab Project', 'Install: npm install --no-audit', 'Run: npm start')
  Invoke-LabGit commit -q -am 'docs: skip audit during install'

  Write-Output "Lab ready: $Path"
  Write-Output 'Next: Set-Location to that folder, then run: git merge docs/update-install'
}
finally {
  Pop-Location
}
