#!/bin/sh
# Close 86Box the way its window's close button would, so it writes the
# NVRAM and the config back, then end the container.
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root openstep)
podman exec gork-vm-openstep python3 /w/tools/close.py 2>/dev/null || true
i=0
while [ "$i" -lt 30 ]; do
    podman ps --format '{{.Names}}' | grep -qx gork-vm-openstep || break
    sleep 1
    i=$((i + 1))
done
podman stop -t 5 gork-vm-openstep >/dev/null 2>&1 || true
podman rm -f gork-vm-openstep >/dev/null 2>&1 || true
