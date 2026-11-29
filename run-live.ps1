# Live run of agent-three-ways against the real model.
#   .\run-live.ps1                 free: prints the cost estimate and stops (nothing is paid)
#   .\run-live.ps1 -Run -MaxUsd 5   paid: runs all 15 questions x 3 approaches, stops if the estimate is above MaxUsd
# The key is read from .env into this window only and is never printed. Output goes to runs\live.log.
#   -Out results-live-2.json         file name under report\ (default results-live.json, or results-live-holdout.json)
#   -Set holdout                     the 10 held-out questions instead of the 15
param([switch]$Run, [double]$MaxUsd = 5, [string]$Out = "", [ValidateSet("main", "holdout")][string]$Set = "main")
if (-not $Out) { $Out = if ($Set -eq "main") { "results-live.json" } else { "results-live-$Set.json" } }
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force runs | Out-Null
$log = "runs\live.log"
"" | Set-Content $log

function Say($msg) { Write-Host $msg; Add-Content $log $msg }

if (-not (Test-Path .env)) { Say "FAIL: .env file not found"; Read-Host "Press Enter to close"; exit 1 }
$key = Get-Content .env -Raw
if ($key) { $key = $key.Trim().Trim('"').Trim("'") }
if ($key -match '^ANTHROPIC_API_KEY\s*=') { $key = ($key -replace '^ANTHROPIC_API_KEY\s*=', '').Trim().Trim('"') }
if (-not $key) { Say "FAIL: .env is empty."; Read-Host "Press Enter to close"; exit 1 }

$env:ANTHROPIC_API_KEY = $key
$ErrorActionPreference = "Continue"
if ($Run) {
  Say "PAID RUN, set $Set, cap `$$MaxUsd"
  & .venv\Scripts\python.exe run.py --mode live --set $Set --i-accept-cost --max-usd $MaxUsd --out $Out 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log -Append
} else {
  Say "ESTIMATE ONLY (free). The run stops right after the estimate."
  & .venv\Scripts\python.exe run.py --mode live --set $Set --i-accept-cost --max-usd 0.01 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log -Append
}
Remove-Item Env:\ANTHROPIC_API_KEY

Say ""
Say "DONE. Tell Claude: finished"
Read-Host "Press Enter to close"
