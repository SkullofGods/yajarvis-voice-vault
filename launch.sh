#!/bin/sh
set -eu
cd /opt/yajarvis-voices
peer=$(cat peer)
find_device() {
  route=$("$@" ip -4 route get "$peer" 2>/dev/null | head -1)
  dev=$(echo "$route" | awk '{for(i=1;i<NF;i++)if($i=="dev")print $(i+1)}')
  addr=$(echo "$route" | awk '{for(i=1;i<NF;i++)if($i=="src")print $(i+1)}')
  case "$dev" in ''|*[!a-zA-Z0-9_.-]*) return 1;; esac
  [ -n "$addr" ] || return 1
  "$@" ip -details link show dev "$dev" 2>/dev/null | grep -Eiq '(^|[[:space:]])(wireguard|amneziawg)([[:space:]]|$)' || return 1
  if [ -n "${container:-}" ]; then
    public=$(docker exec "$container" wg show "$dev" public-key 2>/dev/null) || return 1
  else
    public=$(wg show "$dev" public-key 2>/dev/null) || return 1
  fi
  [ "$public" = "$(cat server.pub)" ] || return 1
  if [ "${mode:-}" = probe ]; then printf '%s\n' "$addr"; exit 0; fi
  export BIND_IP="$addr" PEER_IP="$peer" WG_DEVICE="$dev"
  exec "$@" python3 -I vault.py
}
mode=${1:-}
find_device || :
if command -v docker >/dev/null && command -v nsenter >/dev/null; then
  for container in $(docker ps --format '{{.Names}}' | grep -Ei 'amnezia|wireguard|awg'); do
    pid=$(docker inspect --format '{{.State.Pid}}' "$container")
    [ "$pid" -gt 1 ] && find_device nsenter -t "$pid" -n || :
  done
fi
echo 'No matching WireGuard interface; no listener started.' >&2
exit 1
