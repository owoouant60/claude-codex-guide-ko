<#
.SYNOPSIS
  Copies the AI-002 prompt-template skills into a project for Claude Code and/or Codex. Dry run by default.

.DESCRIPTION
  Destination folders (official docs, checked 2026-11-25):
    Claude Code project skills : <project>\.claude\skills\<name>\SKILL.md
    Codex repository skills    : <project>\.agents\skills\<name>\SKILL.md
  Existing skill folders are never overwritten; they are reported as 'skip-exists'.
  Run validate_skills.py first.

.EXAMPLE
  .\Install-Skills.ps1 -Project D:\code\my-app -Tool both
  .\Install-Skills.ps1 -Project D:\code\my-app -Tool both -Apply
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)] [string]$Project,
  [ValidateSet('claude', 'codex', 'both')] [string]$Tool = 'both',
  [string]$Source = '',
  [switch]$Apply
)

$ErrorActionPreference = 'Stop'
# $MyInvocation.MyCommand.Path was $null inside the param() default in the first test run,
# so the default source folder is resolved here instead.
if (-not $Source) { $Source = Join-Path $PSScriptRoot 'skills' }
if (-not (Test-Path -LiteralPath $Project -PathType Container)) { throw "Project folder not found: $Project" }

$targets = @()
if ($Tool -in @('claude', 'both')) { $targets += [pscustomobject]@{ Tool = 'claude-code'; Dir = (Join-Path $Project '.claude\skills') } }
if ($Tool -in @('codex', 'both')) { $targets += [pscustomobject]@{ Tool = 'codex'; Dir = (Join-Path $Project '.agents\skills') } }

$plan = @(foreach ($skill in (Get-ChildItem -LiteralPath $Source -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') })) {
  foreach ($t in $targets) {
    $dest = Join-Path $t.Dir $skill.Name
    $status = 'copy'
    if (Test-Path -LiteralPath $dest) { $status = 'skip-exists' }
    [pscustomobject]@{ Tool = $t.Tool; Skill = $skill.Name; Destination = $dest.Substring($Project.TrimEnd('\').Length).TrimStart('\'); Status = $status; From = $skill.FullName; To = $dest }
  }
})

$plan | Format-Table Tool, Skill, Destination, Status -AutoSize | Out-String -Width 200 | Write-Output
if (-not $Apply) {
  Write-Output 'DRY RUN: nothing was copied. Re-run with -Apply.'
  return
}
$copied = 0
foreach ($p in @($plan | Where-Object { $_.Status -eq 'copy' })) {
  New-Item -ItemType Directory -Path (Split-Path -Parent $p.To) -Force | Out-Null
  Copy-Item -LiteralPath $p.From -Destination $p.To -Recurse
  $copied++
}
Write-Output ('APPLIED: copied ' + $copied + ', skipped ' + ($plan.Count - $copied))
