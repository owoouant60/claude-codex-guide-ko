<#
.SYNOPSIS
  Runs the whole IN-002 practice (conflict -> inspect -> resolve -> verify, then abort) and records evidence.

.DESCRIPTION
  Creates a lab under %TEMP% with New-ConflictLab.ps1, runs the same git commands the guide shows,
  and checks the expected results. Nothing in this repository is changed except the optional log file.
  With -Save, writes evidence\run-<date>.txt (user profile and TEMP paths are replaced by ~ and %TEMP%).

.EXAMPLE
  .\run_practice.ps1 -Save
#>
param([switch]$Save)

$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = New-Object System.Collections.Generic.List[string]
$failures = New-Object System.Collections.Generic.List[string]

function Write-LabFile([string]$Name, [string[]]$Lines) {
  $full = Join-Path (Get-Location).Path $Name
  [IO.File]::WriteAllText($full, (($Lines -join "`n") + "`n"), (New-Object System.Text.ASCIIEncoding))
}

function Write-Log([string]$s) { $log.Add($s); Write-Host $s }

function Invoke-Step([string]$cmd) {
  Write-Log ('PS> ' + $cmd)
  $out = Invoke-Expression ($cmd + ' 2>&1') | ForEach-Object { "$_" }
  $code = $LASTEXITCODE
  foreach ($l in $out) { Write-Log $l }
  Write-Log ('(exit ' + $code + ')')
  return $code
}

function Test-Expect([bool]$ok, [string]$label) {
  if ($ok) { Write-Log ('  - expect: ' + $label + ' -> OK') }
  else { Write-Log ('  - expect: ' + $label + ' -> MISMATCH'); $failures.Add($label) }
}

$lab = Join-Path $env:TEMP ('git-conflict-lab-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
Write-Log ('# IN-002 practice run - ' + (Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz'))
Write-Log ('Environment: ' + (Get-CimInstance Win32_OperatingSystem).Caption + ' ' + [Environment]::OSVersion.Version.ToString() + ' | PowerShell ' + $PSVersionTable.PSVersion.ToString() + ' | ' + (git --version))
Write-Log ''

Write-Log '## 1. Create the lab'
& (Join-Path $here 'New-ConflictLab.ps1') -Path $lab | ForEach-Object { Write-Log "$_" }
Push-Location -LiteralPath $lab
try {
  $null = Invoke-Step 'git log --oneline --graph --all'

  Write-Log ''
  Write-Log '## 2. Merge and hit the conflict'
  $code = Invoke-Step 'git merge docs/update-install'
  Test-Expect ($code -ne 0) 'merge stops with a non-zero exit code'
  $null = Invoke-Step 'git status --short'
  $status = (git status --porcelain) -join "`n"
  Test-Expect ($status -match '^UU README.md') 'README.md is reported as both modified (UU)'

  Write-Log ''
  Write-Log '## 3. Inspect'
  $null = Invoke-Step 'Get-Content README.md'
  $content = (Get-Content README.md) -join "`n"
  Test-Expect ($content -match '<<<<<<<' -and $content -match '\|\|\|\|\|\|\|' -and $content -match '>>>>>>>') 'markers include the zdiff3 base section (|||||||)'
  Test-Expect ($content -match 'Test: npm test') 'the non-overlapping line (Test: npm test) was merged automatically'
  $null = Invoke-Step 'git show :1:README.md'
  $null = Invoke-Step 'git show :2:README.md'
  $null = Invoke-Step 'git show :3:README.md'
  $code = Invoke-Step 'git diff --check'
  Test-Expect ($code -ne 0) 'git diff --check reports leftover conflict markers'

  Write-Log ''
  Write-Log '## 4. Resolve (keep both intentions: npm ci + --no-audit)'
  Write-LabFile 'README.md' @('# Lab Project', 'Install: npm ci --no-audit', 'Run: npm start', 'Test: npm test')
  Write-Log 'PS> (editor) README.md saved with the resolved text'
  $code = Invoke-Step 'git diff --check'
  Test-Expect ($code -eq 0) 'git diff --check is clean after resolving'
  $null = Invoke-Step 'git add README.md'
  $code = Invoke-Step 'git commit --no-edit'
  Test-Expect ($code -eq 0) 'merge commit created with git commit --no-edit'
  $null = Invoke-Step 'git log --oneline --graph -n 4'
  $parents = (git log -1 --pretty=%P).Trim().Split(' ')
  Test-Expect ($parents.Count -eq 2) 'the new commit has two parents (merge commit)'
  $final = (git show HEAD:README.md) -join "`n"
  Test-Expect ($final -eq "# Lab Project`nInstall: npm ci --no-audit`nRun: npm start`nTest: npm test") 'committed README.md equals the resolved text'

  Write-Log ''
  Write-Log '## 5. Second conflict, then back out with git merge --abort'
  git switch -q -c exp/run-command
  Write-LabFile 'README.md' @('# Lab Project', 'Install: npm ci --no-audit', 'Run: npm run dev', 'Test: npm test')
  git commit -q -am 'exp: run dev server'
  git switch -q main
  Write-LabFile 'README.md' @('# Lab Project', 'Install: npm ci --no-audit', 'Run: node server.js', 'Test: npm test')
  git commit -q -am 'docs: run server directly'
  Write-Log 'PS> (created branch exp/run-command and a conflicting commit on main)'
  $before = (git rev-parse HEAD).Trim()
  $code = Invoke-Step 'git merge exp/run-command'
  Test-Expect ($code -ne 0) 'second merge conflicts'
  $null = Invoke-Step 'git merge --abort'
  $null = Invoke-Step 'git status --short'
  $after = (git rev-parse HEAD).Trim()
  Test-Expect ($before -eq $after) 'HEAD is unchanged after --abort'
  Test-Expect ([string]::IsNullOrEmpty(((git status --porcelain) -join ''))) 'working tree is clean after --abort'
}
finally {
  Pop-Location
}

Write-Log ''
if ($failures.Count -eq 0) { Write-Log 'Result: all expectations matched (passed)' }
else { Write-Log ('Result: ' + $failures.Count + ' mismatch(es) (failed): ' + ($failures -join '; ')) }
Write-Log ('Lab folder kept for inspection: ' + $lab)

if ($Save) {
  $text = ($log -join "`r`n")
  $text = $text.Replace($env:TEMP, '%TEMP%').Replace($HOME, '~')
  $dir = Join-Path $here 'evidence'
  if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
  $dest = Join-Path $dir ('run-' + (Get-Date -Format 'yyyy-MM-dd') + '.txt')
  [IO.File]::WriteAllText($dest, $text + "`r`n", (New-Object System.Text.UTF8Encoding($false)))
  Write-Host ('Saved: ' + $dest.Replace($HOME, '~'))
}
if ($failures.Count -eq 0) { exit 0 } else { exit 1 }
