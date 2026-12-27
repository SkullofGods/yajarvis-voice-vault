#!/bin/sh
set -eu
umask 077
cd /opt/yajarvis-voices
for cmd in ip systemctl python3; do command -v "$cmd" >/dev/null || { echo "Missing: $cmd" >&2; exit 1; }; done
python3 -c 'import socket; assert hasattr(socket,"SO_BINDTODEVICE")'
addr=$(sh launch.sh probe)
python3 - "$addr" <<'PY'
from pathlib import Path
import json, secrets, sys, ipaddress
from vault import read_catalog
ip=ipaddress.IPv4Address(sys.argv[1])
assert any(ip in ipaddress.ip_network(n) for n in ['10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'])
path=Path('catalog/voices.json')
if json.loads(path.read_text()) == {'version':1,'voices':[]}:
    read_catalog(Path('example.json'))
    Path('example.json').replace(path)
read_catalog(path)
if not Path('token').exists():
    Path('token').write_text(secrets.token_hex(32)+'\n')
PY
cat >/etc/systemd/system/yajarvis-vault.service <<'UNIT'
[Unit]
Description=Private YaJarvis voice metadata over WireGuard
After=network-online.target docker.service
StartLimitIntervalSec=0
[Service]
ExecStart=/bin/sh /opt/yajarvis-voices/launch.sh
Restart=always
RestartSec=20
MemoryMax=64M
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
UMask=0077
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable yajarvis-vault.service >&2
systemctl restart yajarvis-vault.service
printf 'VAULT_IP=%s\n' "$addr"
