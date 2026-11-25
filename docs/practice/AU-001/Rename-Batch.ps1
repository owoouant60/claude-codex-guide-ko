<#
.SYNOPSIS
  Batch-renames files. Dry run by default, with collision checks, a plan CSV and an undo CSV (guide AU-001).

.DESCRIPTION
  1. Builds a plan: for every file, NewName = regex replace of the file NAME (never the folder path).
  2. Marks each row:
       ok                     -> will be renamed
       ok-case-only           -> only letter case changes (renamed in two steps through a temp name)
       unchanged              -> pattern did not change the name
       skip-duplicate-target  -> two or more files would get the same name
       skip-target-exists     -> a different file with the new name already exists
       skip-chain             -> the new name belongs to another file that is itself being renamed
       skip-invalid-name      -> empty name, invalid character, or ends with space/dot
  3. Writes the plan to <LogDir>\plan-<time>.csv.
  4. Only with -Apply: renames the ok rows with Rename-Item -LiteralPath and appends every success to
     <LogDir>\undo-<time>.csv immediately, so a partial run can still be undone with Undo-RenameBatch.ps1.

  Paths are always passed with -LiteralPath, so names with [ ] are not treated as wildcards.
  Name comparisons are case-insensitive, like NTFS.

.EXAMPLE
  .\Rename-Batch.ps1 -Path D:\photos -Pattern ' +' -Replacement '_' -LowercaseExtension
  .\Rename-Batch.ps1 -Path D:\photos -Pattern ' +' -Replacement '_' -LowercaseExtension -Apply
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)] [string]$Path,
  [Parameter(Mandatory = $true)] [string]$Pattern,
  [string]$Replacement = '',
  [string]$Filter = '*',
  [switch]$Recurse,
  [switch]$LowercaseExtension,
  [switch]$Apply,
  [string]$LogDir = (Join-Path (Get-Location).Path 'rename-logs')
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Path -PathType Container)) { throw "Folder not found: $Path" }

$regex = New-Object System.Text.RegularExpressions.Regex($Pattern)
$invalid = [IO.Path]::GetInvalidFileNameChars()
$files = @(Get-ChildItem -LiteralPath $Path -File -Filter $Filter -Recurse:$Recurse)

$plan = @(foreach ($f in $files) {
  $new = $regex.Replace($f.Name, $Replacement)
  if ($LowercaseExtension) {
    $ext = [IO.Path]::GetExtension($new)
    $new = $new.Substring(0, $new.Length - $ext.Length) + $ext.ToLowerInvariant()
  }
  [pscustomobject]@{ Directory = $f.DirectoryName; OldName = $f.Name; NewName = $new; Status = '' }
})

# Targets claimed by more than one file (case-insensitive) and files that are being renamed away
$claims = @{}
$away = @{}
foreach ($p in $plan) {
  if ($p.NewName -cne $p.OldName) {
    $k = (Join-Path $p.Directory $p.NewName).ToLowerInvariant()
    if ($claims.ContainsKey($k)) { $claims[$k]++ } else { $claims[$k] = 1 }
    $away[(Join-Path $p.Directory $p.OldName).ToLowerInvariant()] = $true
  }
}

foreach ($p in $plan) {
  $target = Join-Path $p.Directory $p.NewName
  $key = $target.ToLowerInvariant()
  if ($p.NewName -ceq $p.OldName) { $p.Status = 'unchanged' }
  elseif ([string]::IsNullOrWhiteSpace($p.NewName) -or $p.NewName.IndexOfAny($invalid) -ge 0 -or $p.NewName -match '[ .]$') { $p.Status = 'skip-invalid-name' }
  elseif ($claims[$key] -gt 1) { $p.Status = 'skip-duplicate-target' }
  elseif ($p.NewName -ieq $p.OldName) { $p.Status = 'ok-case-only' }
  elseif (Test-Path -LiteralPath $target) {
    if ($away.ContainsKey($key)) { $p.Status = 'skip-chain' } else { $p.Status = 'skip-target-exists' }
  }
  else { $p.Status = 'ok' }
}

if (-not (Test-Path -LiteralPath $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$planFile = Join-Path $LogDir ('plan-' + $stamp + '.csv')
$plan | Export-Csv -LiteralPath $planFile -NoTypeInformation -Encoding UTF8

$plan | Sort-Object OldName | Format-Table OldName, NewName, Status -AutoSize | Out-String -Width 220 | Write-Output
$counts = $plan | Group-Object Status | Sort-Object Name | ForEach-Object { $_.Name + '=' + $_.Count }
Write-Output ('Files: ' + $plan.Count + ' | ' + ($counts -join ', '))
Write-Output ('Plan saved: ' + $planFile)

if (-not $Apply) {
  Write-Output 'DRY RUN: nothing was renamed. Check the plan, then re-run with -Apply.'
  return
}

$undoFile = Join-Path $LogDir ('undo-' + $stamp + '.csv')
$done = 0
$failed = 0
foreach ($p in @($plan | Where-Object { $_.Status -like 'ok*' })) {
  $src = Join-Path $p.Directory $p.OldName
  try {
    if ($p.Status -eq 'ok-case-only') {
      $tmp = $p.OldName + '.renametmp-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
      Rename-Item -LiteralPath $src -NewName $tmp
      Rename-Item -LiteralPath (Join-Path $p.Directory $tmp) -NewName $p.NewName
    }
    else {
      Rename-Item -LiteralPath $src -NewName $p.NewName
    }
    [pscustomobject]@{ Directory = $p.Directory; OldName = $p.OldName; NewName = $p.NewName; RenamedAt = (Get-Date -Format o) } |
      Export-Csv -LiteralPath $undoFile -Append -NoTypeInformation -Encoding UTF8
    $done++
  }
  catch {
    Write-Warning ('Failed: ' + $p.OldName + ' -> ' + $p.NewName + ' : ' + $_.Exception.Message)
    $failed++
  }
}
Write-Output ('APPLIED: renamed ' + $done + ', failed ' + $failed + ', skipped ' + ($plan.Count - $done - $failed))
if ($done -gt 0) { Write-Output ('Undo log: ' + $undoFile) }
