#!/bin/sh
# Build the DOS zip from this tree and run testing/dostest.py on FreeDOS in
# QEMU, inside the container (offline: fetch.sh must have been run first).
# For the other DOS/Windows configurations see README.md.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-doswin}
export VM_IMAGE
. "$here/../lib/vm.sh"
W=$(vm_root doswin)
IMG=$VM_IMAGE
[ -f "$W/dostest/FD13-FloppyEdition.zip" ] || vm_die "run testing/vm/doswin/fetch.sh base first"
if ! podman image exists "$IMG"; then
    podman build -q -t "$IMG" -f "$here/Containerfile" "$here"
fi
podman run --rm -v "$W:/vm:z" -v "$repo:/src:ro,z" "$IMG" sh -eu -c '
rm -rf /tmp/gork /vm/out /vm/work
cp -a /src /tmp/gork
rm -rf /tmp/gork/.git
cd /tmp/gork
sh dosbuild.sh /vm/out /vm/work >/dev/null
zip=$(ls /vm/out/gork-*-dos.zip | head -1)
echo "built $zip"
GORK_VM=/vm python3 testing/dostest.py "$zip"
'
