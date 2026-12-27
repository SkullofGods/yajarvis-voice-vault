#!/bin/sh
set -eu
umask 077
base=/opt/yajarvis-voices
[ "$(id -u)" = 0 ] || { echo 'Run as root' >&2; exit 1; }
mkdir -p /opt
uname -sm
df -h /opt
awk '/MemTotal:|MemAvailable:/ {print}' /proc/meminfo
free_kb=$(df -Pk /opt | awk 'NR==2 {print $4}')
[ "$free_kb" -ge 1048576 ] || { echo 'Less than 1 GiB free, installation stopped.' >&2; exit 1; }
for dir in "$base" "$base/catalog" "$base/models" "$base/previews" "$base/samples"; do
  if [ -L "$dir" ]; then echo 'Unexpected symlink' >&2; exit 1; fi
  if [ -e "$dir" ]; then
    [ -d "$dir" ] && [ "$(stat -c '%u:%a' "$dir")" = '0:700' ] || { echo "Existing path not private: $dir" >&2; exit 1; }
  else
    mkdir -m 700 "$dir"
  fi
done
index=$base/catalog/voices.json
if [ ! -e "$index" ] && [ ! -L "$index" ]; then
  printf '%s\n' '{"version":1,"voices":[]}' > "$index"
fi
[ -f "$index" ] && [ ! -L "$index" ] && [ "$(stat -c '%u:%a' "$index")" = '0:600' ] || exit 1
du -sh "$base"
echo 'Private vault ready: /opt/yajarvis-voices'
