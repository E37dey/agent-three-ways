# Loads the API key from .env (this window only), checks it without printing it,
# then runs the free exact token count. Output is also saved to runs\token-check.log.
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force runs | Out-Null
$log = "runs\token-check.log"
"" | Set-Content $log

function Say($msg) { Write-Host $msg; Add-Content $log $msg }

if (-not (Test-Path .env)) { Say "FAIL: .env file not found"; Read-Host "Press Enter to close"; exit 1 }

$key = Get-Content .env -Raw
if ($key) { $key = $key.Trim().Trim('"').Trim("'") }
if ($key -match '^ANTHROPIC_API_KEY\s*=') { $key = ($key -replace '^ANTHROPIC_API_KEY\s*=', '').Trim().Trim('"') }

if (-not $key) { Say "FAIL: .env is empty. Paste the key, save with Ctrl+S, run again."; Read-Host "Press Enter to close"; exit 1 }
Say ("key length: " + $key.Length + "  starts with sk-ant-: " + $key.StartsWith("sk-ant-"))

$env:ANTHROPIC_API_KEY = $key
$ErrorActionPreference = "Continue"
& .venv\Scripts\python.exe run.py --mode offline --tokens auto 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log -Append
Remove-Item Env:\ANTHROPIC_API_KEY

Say ""
Say "DONE. Tell Claude: finished"
Read-Host "Press Enter to close"
