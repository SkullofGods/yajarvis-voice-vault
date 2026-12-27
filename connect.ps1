param([string]$Config="$env:USERPROFILE\Downloads\amnezia_for_wireguard.conf", [string]$Server, [int]$Port=22, [string]$IdentityFile, [switch]$NoToken)
$ErrorActionPreference='Stop'
$address=(Select-String -LiteralPath $Config -Pattern '^\s*Address\s*=\s*([\d.]+)/32' | Select-Object -First 1).Matches[0].Groups[1].Value
if (!$Server) { $Server=(Select-String -LiteralPath $Config -Pattern '^\s*Endpoint\s*=\s*([\w.-]+):' | Select-Object -First 1).Matches[0].Groups[1].Value }
if ($Server -notmatch '^[a-zA-Z0-9][a-zA-Z0-9.-]+$' -or $Port -lt 1 -or $Port -gt 65535) { throw 'Invalid server or port' }
function CheckPrivate([string]$ip) {
  if ($ip -notmatch '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)' -or [ipaddress]::Parse($ip).ToString() -ne $ip) { throw 'Expected a private WireGuard address' }
}
CheckPrivate $address
$serverKey=(Select-String -LiteralPath $Config -Pattern '^\s*PublicKey\s*=\s*(\S+)' | Select-Object -First 1).Matches[0].Groups[1].Value
if ($serverKey -notmatch '^[A-Za-z0-9+/]{43}=$') {throw 'Invalid WireGuard peer public key'}
$plugin=Join-Path $PSScriptRoot '..\yajarvis-plugin-multi-llm'
$node=(Get-Command node.exe).Source
$script="set -eu`numask 077`ncd /opt/yajarvis-voices`necho '$address' >peer`necho '$serverKey' >server.pub`n"
foreach ($file in 'launch.sh','vault.py','voices.json') {
  $dest=if ($file -eq 'voices.json') {'example.json'} else {$file}
  $body=[IO.File]::ReadAllText((Join-Path $PSScriptRoot $file)).Replace("`r",'')
  $encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($body))
  $script+="echo '$encoded' | base64 -d >$dest`n"
}
$script+=[IO.File]::ReadAllText((Join-Path $PSScriptRoot 'deploy.sh')).Replace("`r",'')
$payload=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script))
$sshArgs=@('-o','StrictHostKeyChecking=yes','-p',"$Port")
if ($IdentityFile) { $sshArgs+=@('-i',$IdentityFile,'-o','BatchMode=yes') }
$result=& ssh @sshArgs "root@$Server" "echo '$payload' | base64 -d | sh -s"
if ($LASTEXITCODE -ne 0) { throw 'Deployment failed. Check the error above.' }
$ip=($result | Where-Object { $_ -match '^VAULT_IP=' } | Select-Object -Last 1) -replace '^VAULT_IP=',''
CheckPrivate $ip
Push-Location $plugin
try {
  & $node private.mjs $ip
  if ($LASTEXITCODE -ne 0) {throw 'Private build failed'}
  Compress-Archive -Path dist/private/main.lua,dist/private/plugin.json,icon.svg -DestinationPath dist/jarvis-plugin-private.zip -Force
  Write-Host 'Built dist/jarvis-plugin-private.zip.'
  if ($NoToken) {
    & ssh @sshArgs "root@$Server" 'systemctl is-active yajarvis-vault'
  } else {
    Write-Host 'Copy the token below ONLY into the plugin password field.'
    & ssh @sshArgs "root@$Server" 'systemctl is-active --quiet yajarvis-vault && cat /opt/yajarvis-voices/token'
  }
  if ($LASTEXITCODE -ne 0) { throw 'Vault is not active or SSH failed' }
} finally { Pop-Location }
