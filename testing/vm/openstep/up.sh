#!/bin/sh
# Boot OPENSTEP 4.2 (Intel) in 86Box (the shared testing/vm/86box
# Containerfile image, Xvfb :1 inside the container).
#   up.sh i   fresh blank 1 GB disk and the default vm/86box.cfg
#   up.sh     boot the existing disk with its vm/86box.cfg
# The VM is the podman container gork-vm-openstep; console keys go through
# key.sh (xdotool) and screenshots through shot.sh (xwd), because 86Box's
# mouse under Xvfb produces garbage pointer motion (avoid the mouse).
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
. "$here/../lib/vm.sh"
W=$(vm_root openstep)
M=$W/media
B=$W/86box
[ -x "$B/squashfs-root/AppRun" ] && [ -f "$M/Openstep-4.2-Intel-Developer.iso" ] || \
    vm_die "no OPENSTEP media or 86Box in $W: run $here/fetch.sh first"
command -v podman >/dev/null 2>&1 || vm_die "86Box runs in podman (testing/vm/86box/Containerfile)"
mkdir -p "$W/vm/nvr" "$W/img" "$W/xfer" "$W/shots" "$W/tools"
cp "$here/sh.py" "$here/up.py" "$here/close.py" \
   "$here/key.sh" "$here/shot.sh" "$here/disk.sh" "$W/tools/"

if [ "$1" = i ]; then
    rm -f "$W/img/os42.img"
    cp "$here/86box.cfg" "$W/vm/86box.cfg"
    shift
fi
[ -f "$W/img/os42.img" ] || vm_die "no $W/img/os42.img: run up.sh i (and install OPENSTEP per README.md)"
[ -f "$W/vm/86box.cfg" ] || cp "$here/86box.cfg" "$W/vm/86box.cfg"
[ -f "$W/vm/fd0.img" ] || dd if=/dev/zero of="$W/vm/fd0.img" bs=512 count=2880 2>/dev/null

if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
    echo "vm: building $VM_IMAGE"
    podman build -q -t "$VM_IMAGE" -f "$here/../86box/Containerfile" "$here/../86box" >/dev/null
fi

# close an old instance the way its window's close button would, so NVRAM
# and the config are written back
if podman container exists gork-vm-openstep 2>/dev/null; then
    if podman ps --format '{{.Names}}' | grep -qx gork-vm-openstep; then
        podman exec gork-vm-openstep python3 /w/tools/close.py >/dev/null 2>&1 || true
        i=0
        while [ "$i" -lt 20 ]; do
            podman ps --format '{{.Names}}' | grep -qx gork-vm-openstep || break
            sleep 1
            i=$((i + 1))
        done
    fi
    podman rm -f gork-vm-openstep >/dev/null 2>&1 || true
fi
newnvr=0
[ -f "$W/vm/nvr/p55t2p4.nvr" ] || newnvr=1

podman run -d --rm --init --name gork-vm-openstep \
    -v "$B:/86box:Z" -v "$W:/w:Z" \
    -e QT_QPA_PLATFORM=xcb -e DISPLAY=:1 "$VM_IMAGE" \
    sh -c 'Xvfb :1 -screen 0 1024x768x24 -extension Composite >/dev/null 2>&1 & sleep 2; cd /w/vm && exec /86box/squashfs-root/AppRun -N -R /86box/roms/roms-6.0 -P /w/vm -L /w/vm/86box.log' >/dev/null
i=0
while [ "$i" -lt 60 ]; do
    if podman exec gork-vm-openstep sh -c 'xdotool search --name 86Box >/dev/null 2>&1'; then
        if [ "$newnvr" = 1 ]; then
            # first boot: the Award BIOS stops at "CMOS checksum error -
            # Defaults loaded. Press F1 to continue"; send F1 until it is
            # past that prompt (86Box writes the NVRAM on exit)
            j=0
            while [ "$j" -lt 10 ]; do
                sleep 2
                podman exec gork-vm-openstep sh -c 'w=$(xdotool search --name 86Box | head -1); xdotool windowactivate --sync $w 2>/dev/null; xdotool windowfocus --sync $w 2>/dev/null; xdotool key F1' >/dev/null 2>&1 || true
                j=$((j + 1))
            done
        fi
        echo "vm: 86Box is up at $W (container gork-vm-openstep)"
        exit 0
    fi
    sleep 0.5
    i=$((i + 1))
done
vm_die "86Box did not open its window (see $W/vm/86box.log)"
