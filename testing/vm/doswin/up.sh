#!/bin/sh
# Run a command in the DOS/Windows container with the media/VM directory at
# /vm and this repository at /vm/src (the paths the scripts use).
#   up.sh            interactive shell
#   up.sh CMD...     run CMD
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-doswin}
export VM_IMAGE
. "$here/../lib/vm.sh"
W=$(vm_root doswin)
IMG=$VM_IMAGE
mkdir -p "$W"
if ! podman image exists "$IMG"; then
    podman build -q -t "$IMG" -f "$here/Containerfile" "$here"
fi
[ $# -gt 0 ] || set -- sh
exec podman run --rm -it --name gork-vm-doswin \
    -v "$W:/vm:z" -v "$repo:/vm/src:z" "$IMG" "$@"
