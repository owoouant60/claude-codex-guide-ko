<#
.SYNOPSIS
  Creates a NEW sample folder with tricky file names for the AU-001 rename practice.

.DESCRIPTION
  Includes spaces, double spaces, [brackets] (wildcard characters), upper-case extensions,
  a Korean file name, and names that collide after renaming. Each file holds unique text,
  so you can prove later that contents moved with the right names.
  Refuses to run if the folder already exists.
#>
param(
  [string]$Path = (Join-Path $env:TEMP ('rename-lab-' + (Get-Date -Format 'yyyyMMdd-HHmmss')))
)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $Path) { throw "Folder already exists: $Path" }
New-Item -ItemType Directory -Path $Path | Out-Null

# Korean words built from code points so this script stays ASCII (Windows PowerShell 5.1 reads
# BOM-less scripts with the system code page).  0xD68C 0xC758 0xB85D = "meeting notes" in Korean.
$korean = -join [char[]](0xD68C, 0xC758, 0xB85D)

$names = @(
  'IMG 0001.JPG',
  'IMG 0002.JPG',
  'IMG_0002.JPG',
  'Report [final].DOCX',
  ($korean + ' 2026-11-03.txt'),
  'notes  draft.txt',
  'notes draft.txt',
  'readme.TXT',
  'keep.txt'
)
foreach ($n in $names) {
  $full = Join-Path $Path $n
  [IO.File]::WriteAllText($full, ('sample content of: ' + $n), (New-Object System.Text.UTF8Encoding($false)))
}
Write-Output "Sample ready: $Path ($($names.Count) files)"
