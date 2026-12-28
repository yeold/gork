#!/bin/sh
# Boot Mac OS X 10.4 Tiger (PowerPC) on QEMU's mac99 (a G4).
#   up.sh       boot the installed disk ($W/disk.qcow2)
#   up.sh i     make a fresh empty 4 GB disk and boot the install DVD
# The VM is the podman container gork-vm-tiger; its ssh (22) is forwarded to
# the host as 127.0.0.1:2328 (see g.sh), and its QEMU monitor is
# $W/mon.sock (m.py) for the graphical install.  No window: the screen is
# read with screendumps through the monitor.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-tiger-qemu}
. "$here/../lib/vm.sh"
W=$(vm_root tiger)
D=$W/dl
[ -f "$D/tiger.toast" ] || vm_die "no $D/tiger.toast: run $here/fetch.sh first"
command -v podman >/dev/null 2>&1 || vm_die "the Tiger VM runs in podman ($here/Containerfile)"
mkdir -p "$W/shots" "$W/xfer"
if [ ! -f "$W/id_tiger" ]; then
    ssh-keygen -q -t rsa -b 1024 -N '' -f "$W/id_tiger"
fi

if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
    echo "vm: building $VM_IMAGE"
    podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
fi

boot=c
if [ "$1" = i ]; then
    rm -f "$W/disk.qcow2"
    podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
        qemu-img create -f qcow2 /vm/disk.qcow2 4G >/dev/null
    boot=d
    shift
fi
[ -f "$W/disk.qcow2" ] || vm_die "no $W/disk.qcow2: run up.sh i (and install Tiger per README.md)"

podman rm -f gork-vm-tiger >/dev/null 2>&1 || true
i=0
while podman container exists gork-vm-tiger 2>/dev/null; do
    i=$((i + 1))
    [ "$i" -gt 20 ] && break
    sleep 0.5
done
rm -f "$W/mon.sock"
podman run -d --replace --name gork-vm-tiger -p 2328:2328 -v "$W:/vm:z" "$VM_IMAGE" \
    qemu-system-ppc -M mac99,via=pmu -cpu G4 -m 512 -display none -g 1024x768x32 \
    -monitor unix:/vm/mon.sock,server,nowait \
    -drive file=/vm/disk.qcow2,if=none,id=hd -device ide-hd,drive=hd,bus=ide.0 \
    -drive file=/vm/dl/tiger.toast,format=raw,media=cdrom,if=none,id=cd -device ide-cd,drive=cd,bus=ide.1 \
    -netdev user,id=n0,hostfwd=tcp::2328-:22 -device sungem,netdev=n0 \
    -device usb-kbd -boot $boot "$@" >/dev/null
i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1))
    [ "$i" -gt 50 ] && { podman logs gork-vm-tiger; vm_die "no monitor socket"; }
    sleep 0.2
done
echo "vm: QEMU mac99 is up at $W (container gork-vm-tiger, ssh on 127.0.0.1:2328)"
