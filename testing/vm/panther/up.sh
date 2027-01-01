#!/bin/sh
# Boot the prebuilt Mac OS X 10.3 Panther qcow2 on QEMU's mac99 (a G4).
#   up.sh        boot it to the desktop
#   up.sh -s     boot to single-user (root shell on the monitor screen)
# The VM is the podman container gork-vm-panther; its ssh (22) is forwarded
# to the host as 127.0.0.1:2329 (see g.sh), and its QEMU monitor is
# $W/mon.sock (mon.py).  No window: the screen is read with screendumps.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-panther-qemu}
. "$here/../lib/vm.sh"
W=$(vm_root panther)
D=$W/dl
[ -f "$D/MacOSPanther.img" ] || vm_die "no $D/MacOSPanther.img: run $here/fetch.sh first"
command -v podman >/dev/null 2>&1 || vm_die "the Panther VM runs in podman ($here/Containerfile)"
mkdir -p "$W/shots" "$W/xfer"
if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
    echo "vm: building $VM_IMAGE"
    podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
fi
if [ ! -f "$W/id_panther" ]; then
    ssh-keygen -q -t rsa -b 2048 -N '' -f "$W/id_panther"
fi

podman rm -f gork-vm-panther >/dev/null 2>&1 || true
i=0
while podman container exists gork-vm-panther 2>/dev/null; do
    i=$((i + 1)); [ "$i" -gt 20 ] && break; sleep 0.5
done
rm -f "$W/mon.sock"
extra=""
[ "$1" = -s ] && extra="-prom-env boot-args=-s"
# shellcheck disable=SC2086
podman run -d --replace --name gork-vm-panther -p 2329:2329 -v "$W:/vm:z" "$VM_IMAGE" \
    qemu-system-ppc -M mac99,via=pmu -cpu G4 -m 512 -display none -g 1024x768x32 \
    $extra \
    -monitor unix:/vm/mon.sock,server,nowait \
    -drive file=/vm/dl/MacOSPanther.img,format=qcow2,if=none,id=hd \
    -device ide-hd,drive=hd,bus=ide.0 \
    -netdev user,id=n0,hostfwd=tcp::2329-:22 -device sungem,netdev=n0 \
    -device usb-kbd -boot c >/dev/null
i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1))
    [ "$i" -gt 50 ] && { podman logs gork-vm-panther; vm_die "no monitor socket"; }
    sleep 0.2
done
echo "vm: QEMU mac99 is up at $W (container gork-vm-panther, ssh on 127.0.0.1:2329)"
