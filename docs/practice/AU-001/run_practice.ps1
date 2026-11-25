<#
.SYNOPSIS
  Runs the AU-001 practice end to end and checks the expected results. With -Save, writes evidence.

.DESCRIPTION
  sample -> built-in -WhatIf demo -> wildcard trap demo -> dry run (must change nothing)
  -> apply -> verify names and contents -> undo dry run -> undo apply -> verify full restore.
  Works only inside a new folder under %TEMP%. User profile and TEMP paths are masked in the saved log.
#>
param([switch]$Save)

$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = New-Object System.Collections.Generic.List[string]
$failures = New-Object System.Collections.Generic.List[string]
function Write-Log([string]$s) { $log.Add($s); Write-Host $s }
function Test-Expect([bool]$ok, [string]$label) {
  if ($ok) { Write-Log ('  - expect: ' + $label + ' -> OK') } else { Write-Log ('  - expect: ' + $label + ' -> MISMATCH'); $failures.Add($label) }
}
function Get-Manifest([string]$dir) {
  $m = @{}
  Get-ChildItem -LiteralPath $dir -File | ForEach-Object { $m[$_.Name] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
  return $m
}
function Invoke-Child([string]$script) {
  # Runs a command in a child Windows PowerShell so -WhatIf host messages and errors can be captured.
  $out = & powershell -NoProfile -NonInteractive -Command $script 2>&1 | ForEach-Object { "$_" }
  foreach ($l in $out) { if ($l.Trim()) { Write-Log ('    ' + $l.Trim()) } }
}

$root = Join-Path $env:TEMP ('rename-practice-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $root | Out-Null
$lab = Join-Path $root 'files'
$logs = Join-Path $root 'logs'

Write-Log ('# AU-001 practice run - ' + (Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz'))
Write-Log ('Environment: ' + (Get-CimInstance Win32_OperatingSystem).Caption + ' ' + [Environment]::OSVersion.Version.ToString() + ' | PowerShell ' + $PSVersionTable.PSVersion.ToString())
Write-Log ''

Write-Log '## 1. Sample folder'
& (Join-Path $here 'New-RenameSample.ps1') -Path $lab | ForEach-Object { Write-Log "$_" }
$original = Get-Manifest $lab
Get-ChildItem -LiteralPath $lab -File | Sort-Object Name | ForEach-Object { Write-Log ('  ' + $_.Name) }

Write-Log ''
Write-Log '## 2. Built-in dry run: Rename-Item -WhatIf (child process output)'
Invoke-Child ("Set-Location -LiteralPath '" + $lab + "'; Rename-Item -LiteralPath 'IMG 0001.JPG' -NewName 'IMG_0001.jpg' -WhatIf")
Test-Expect ((Test-Path -LiteralPath (Join-Path $lab 'IMG 0001.JPG')) -and -not (Test-Path -LiteralPath (Join-Path $lab 'IMG_0001.jpg'))) '-WhatIf did not rename the file'

Write-Log ''
Write-Log '## 3. Wildcard trap: -Path treats [ ] as wildcard characters, -LiteralPath does not'
Invoke-Child ("Set-Location -LiteralPath '" + $lab + "'; Rename-Item -Path 'Report [final].DOCX' -NewName 'x.docx' -WhatIf")
Invoke-Child ("Set-Location -LiteralPath '" + $lab + "'; Rename-Item -LiteralPath 'Report [final].DOCX' -NewName 'x.docx' -WhatIf")

Write-Log ''
Write-Log '## 4. Case-only rename with plain Rename-Item (on a scratch copy)'
$case = Join-Path $root 'case-test'
New-Item -ItemType Directory -Path $case | Out-Null
Set-Content -LiteralPath (Join-Path $case 'readme.TXT') -Value 'x'
Invoke-Child ("Set-Location -LiteralPath '" + $case + "'; Rename-Item -LiteralPath 'readme.TXT' -NewName 'readme.txt'; (Get-ChildItem -File).Name")

Write-Log ''
Write-Log '## 5. Rename-Batch.ps1 dry run (default)'
Write-Log "PS> .\Rename-Batch.ps1 -Path <lab> -Pattern ' +' -Replacement '_' -LowercaseExtension -LogDir <logs>"
& (Join-Path $here 'Rename-Batch.ps1') -Path $lab -Pattern ' +' -Replacement '_' -LowercaseExtension -LogDir $logs |
  ForEach-Object { foreach ($l in ("$_" -split "`r?`n")) { if ($l.Trim()) { Write-Log $l.TrimEnd() } } }
$afterDry = Get-Manifest $lab
$same = ($afterDry.Count -eq $original.Count)
foreach ($k in $original.Keys) { if (-not $afterDry.ContainsKey($k) -or $afterDry[$k] -ne $original[$k]) { $same = $false } }
Test-Expect $same 'dry run changed nothing (same names and SHA-256 hashes)'
$planCsv = @(Get-ChildItem -LiteralPath $logs -Filter 'plan-*.csv')
Test-Expect ($planCsv.Count -eq 1) 'plan CSV was written'
$plan = Import-Csv -LiteralPath $planCsv[0].FullName -Encoding UTF8
$status = @{}; foreach ($r in $plan) { $status[$r.OldName] = $r.Status }
$korean = -join [char[]](0xD68C, 0xC758, 0xB85D)
Test-Expect ($status['IMG 0001.JPG'] -eq 'ok') 'IMG 0001.JPG -> ok'
Test-Expect ($status['IMG 0002.JPG'] -eq 'skip-duplicate-target' -and $status['IMG_0002.JPG'] -eq 'skip-duplicate-target') 'IMG 0002.JPG and IMG_0002.JPG -> skip-duplicate-target'
Test-Expect ($status['notes  draft.txt'] -eq 'skip-duplicate-target' -and $status['notes draft.txt'] -eq 'skip-duplicate-target') 'two notes files -> skip-duplicate-target'
Test-Expect ($status['readme.TXT'] -eq 'ok-case-only') 'readme.TXT -> ok-case-only'
Test-Expect ($status['Report [final].DOCX'] -eq 'ok') 'Report [final].DOCX -> ok'
Test-Expect ($status[($korean + ' 2026-11-03.txt')] -eq 'ok') 'Korean file name -> ok'
Test-Expect ($status['keep.txt'] -eq 'unchanged') 'keep.txt -> unchanged'

Write-Log ''
Write-Log '## 6. Apply'
Start-Sleep -Seconds 1  # new timestamp for the log file names
& (Join-Path $here 'Rename-Batch.ps1') -Path $lab -Pattern ' +' -Replacement '_' -LowercaseExtension -LogDir $logs -Apply |
  ForEach-Object { foreach ($l in ("$_" -split "`r?`n")) { if ($l -match '^(APPLIED|Undo log|Files:)') { Write-Log $l.TrimEnd() } } }
$afterApply = Get-Manifest $lab
Write-Log 'Files after apply:'
$afterApply.Keys | Sort-Object | ForEach-Object { Write-Log ('  ' + $_) }
$expected = @{
  'IMG 0001.JPG' = 'IMG_0001.jpg'; 'Report [final].DOCX' = 'Report_[final].docx'; ($korean + ' 2026-11-03.txt') = ($korean + '_2026-11-03.txt');
  'readme.TXT' = 'readme.txt'; 'IMG 0002.JPG' = 'IMG 0002.JPG'; 'IMG_0002.JPG' = 'IMG_0002.JPG'; 'notes  draft.txt' = 'notes  draft.txt';
  'notes draft.txt' = 'notes draft.txt'; 'keep.txt' = 'keep.txt'
}
$okMove = $true
foreach ($old in $expected.Keys) {
  $new = $expected[$old]
  $actual = @(Get-ChildItem -LiteralPath $lab -File | Where-Object { $_.Name -ceq $new })
  if ($actual.Count -ne 1 -or $afterApply[$new] -ne $original[$old]) { $okMove = $false; Write-Log ('  mismatch: ' + $old + ' -> ' + $new) }
}
Test-Expect $okMove 'every file has the expected name (exact case) and its original content hash'
$undoCsv = @(Get-ChildItem -LiteralPath $logs -Filter 'undo-*.csv')
Test-Expect ($undoCsv.Count -eq 1 -and @(Import-Csv -LiteralPath $undoCsv[0].FullName -Encoding UTF8).Count -eq 4) 'undo CSV has 4 rows'

Write-Log ''
Write-Log '## 7. Undo: dry run, then apply'
& (Join-Path $here 'Undo-RenameBatch.ps1') -UndoLog $undoCsv[0].FullName |
  ForEach-Object { foreach ($l in ("$_" -split "`r?`n")) { if ($l.Trim()) { Write-Log $l.TrimEnd() } } }
$afterUndoDry = Get-Manifest $lab
Test-Expect ($afterUndoDry.Count -eq $afterApply.Count -and -not ($afterUndoDry.Keys | Where-Object { -not $afterApply.ContainsKey($_) })) 'undo dry run changed nothing'
& (Join-Path $here 'Undo-RenameBatch.ps1') -UndoLog $undoCsv[0].FullName -Apply |
  ForEach-Object { foreach ($l in ("$_" -split "`r?`n")) { if ($l -match '^UNDONE') { Write-Log $l } } }
$restored = Get-Manifest $lab
$back = ($restored.Count -eq $original.Count)
foreach ($k in $original.Keys) {
  $exact = @(Get-ChildItem -LiteralPath $lab -File | Where-Object { $_.Name -ceq $k })
  if ($exact.Count -ne 1 -or $restored[$k] -ne $original[$k]) { $back = $false; Write-Log ('  not restored: ' + $k) }
}
Test-Expect $back 'all original names (exact case) and hashes are back'

Write-Log ''
if ($failures.Count -eq 0) { Write-Log 'Result: all expectations matched (passed)' } else { Write-Log ('Result: ' + $failures.Count + ' mismatch(es) (failed): ' + ($failures -join '; ')) }

if ($Save) {
  $text = ($log -join "`r`n").Replace($env:TEMP, '%TEMP%').Replace($HOME, '~')
  $dir = Join-Path $here 'evidence'
  if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
  $dest = Join-Path $dir ('run-' + (Get-Date -Format 'yyyy-MM-dd') + '.txt')
  [IO.File]::WriteAllText($dest, $text + "`r`n", (New-Object System.Text.UTF8Encoding($false)))
  Write-Host ('Saved: ' + $dest.Replace($HOME, '~'))
}
Remove-Item -LiteralPath $root -Recurse -Force
if ($failures.Count -eq 0) { exit 0 } else { exit 1 }
