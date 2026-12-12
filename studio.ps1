# code-studio: PowerShell shortcut -  .\studio.ps1 map my_project
Set-Location -Path $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 studio.py @args } else { python studio.py @args }
exit $LASTEXITCODE
