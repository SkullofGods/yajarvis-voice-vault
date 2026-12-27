param([Parameter(Mandatory=$true)][string]$Server, [int]$Port=22)
$ErrorActionPreference='Stop'
if ($Server -notmatch '^[a-zA-Z0-9][a-zA-Z0-9.-]+$' -or $Port -lt 1 -or $Port -gt 65535) { throw 'Invalid server or port' }
$script = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'install.sh')).Replace("`r", '')
$payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script))
& ssh -o StrictHostKeyChecking=ask -p $Port "root@$Server" "echo '$payload' | base64 -d | sh -s"
if ($LASTEXITCODE -ne 0) { throw 'Vault installation failed' }
