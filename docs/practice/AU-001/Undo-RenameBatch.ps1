<#
.SYNOPSIS
  Reverses a Rename-Batch.ps1 run from its undo CSV. Dry run by default (guide AU-001).

.DESCRIPTION
  Reads the undo log in reverse order and renames NewName back to OldName.
  A row is skipped when the renamed file is missing or when another file already uses the old name.

.EXAMPLE
  .\Undo-RenameBatch.ps1 -UndoLog .\rename-logs\undo-20261125-163000.csv
  .\Undo-RenameBatch.ps1 -UndoLog .\rename-logs\undo-20261125-163000.csv -Apply
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)] [string]$UndoLog,
  [switch]$Apply
)

$ErrorActionPreference = 'Stop'
$rows = @(Import-Csv -LiteralPath $UndoLog -Encoding UTF8)
[array]::Reverse($rows)

$plan = @(foreach ($r in $rows) {
  $cur = Join-Path $r.Directory $r.NewName
  $orig = Join-Path $r.Directory $r.OldName
  $caseOnly = $r.OldName -ieq $r.NewName
  $state = 'ok'
  if (-not (Test-Path -LiteralPath $cur)) { $state = 'skip-missing' }
  elseif ((-not $caseOnly) -and (Test-Path -LiteralPath $orig)) { $state = 'skip-original-name-taken' }
  [pscustomobject]@{ Directory = $r.Directory; From = $r.NewName; To = $r.OldName; CaseOnly = $caseOnly; Status = $state }
})

$plan | Format-Table From, To, Status -AutoSize | Out-String -Width 220 | Write-Output
if (-not $Apply) {
  Write-Output 'DRY RUN: nothing was renamed. Re-run with -Apply to restore the rows marked ok.'
  return
}

$done = 0
foreach ($p in @($plan | Where-Object { $_.Status -eq 'ok' })) {
  $src = Join-Path $p.Directory $p.From
  if ($p.CaseOnly) {
    $tmp = $p.From + '.renametmp-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    Rename-Item -LiteralPath $src -NewName $tmp
    Rename-Item -LiteralPath (Join-Path $p.Directory $tmp) -NewName $p.To
  }
  else {
    Rename-Item -LiteralPath $src -NewName $p.To
  }
  $done++
}
Write-Output ('UNDONE: restored ' + $done + ' of ' + $plan.Count)
