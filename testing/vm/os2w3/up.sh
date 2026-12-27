#!/bin/sh
# Boot OS/2 Warp 3 Connect in QEMU.
#
#   testing/vm/os2w3/fetch.sh        media into $GORK_VM/os2w3/dl, once
#   testing/vm/os2w3/up.sh i         blank 500 MB disk, boot Disk0.img (installer)
#   testing/vm/os2w3/install.py      drive the installer (floppies, CD, PM)
#   testing/vm/os2w3/up.sh           boot the installed disk (text-mode CMD)
#   testing/vm/os2w3/provision.sh    EMX, PDCurses, gork, checks
#
# QEMU: pc, 64 MB, pentium, std VGA, IDE 0 the disk, IDE 1 (index 2) the
# Installation CD, a PCnet card on QEMU's user network (mac 52:54:00:12:34:56),
# monitor on $W/mon.sock.  Warp 3 has no serial console; the VGA text
# console is read through lib/vmcon.py and the PM installer through
# screendumps (gui.py), as in testing/vm/os2.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-os2w3-qemu}   # before vm.sh: it defaults it
. "$here/../lib/vm.sh"
W=$(vm_root os2w3)
D=$W/dl
[ -f "$D/Installation.iso" ] || \
    vm_die "no $D/Installation.iso: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots" "$W/tools"
vm_stop os2w3 "$W"
rm -f "$W/mon.sock" "$W/qemu.log" "$W/qemu.pid"

if [ "$(vm_mode)" = podman ]; then
    if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
        echo "vm: building $VM_IMAGE"
        podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
    fi
fi

if [ "${1:-}" = i ]; then
    shift
    rm -f "$W/os2w3.qcow2"
    case $(vm_mode) in
    host)
        qemu-img create -f qcow2 "$W/os2w3.qcow2" 500M >/dev/null ;;
    podman)
        vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            qemu-img create -f qcow2 /vm/os2w3.qcow2 500M >/dev/null ;;
    esac
    boot=a
    [ -f "$D/Disk0.img" ] || vm_die "no $D/Disk0.img: run $here/fetch.sh first"
    floppy="$D/${FD:-Disk0.img}"
else
    [ -f "$W/os2w3.qcow2" ] || \
        vm_die "no $W/os2w3.qcow2: run $here/up.sh i and install.py first"
    boot=c
    floppy="$W/${FD:-xfer.img}"
fi

if [ -f "$floppy" ]; then
    fdrive="-drive file=$floppy,format=raw,if=floppy,index=0"
else
    fdrive=""
fi
VM_QEMU_BIN=${VM_QEMU_BIN:-qemu-system-i386} vm_qemu_start os2w3 "$W" \
    -m "${MEM:-64}" -machine pc -cpu "${QCPU:-pentium}" -rtc base=localtime \
    -display none -vga "${VGA:-std}" \
    -monitor "unix:$W/mon.sock,server,nowait" \
    -drive "file=$W/os2w3.qcow2,if=ide,index=0" \
    -drive "file=$D/Installation.iso,media=cdrom,if=ide,index=2" \
    $fdrive \
    -netdev "user,id=n0" \
    -device "${NIC:-pcnet},netdev=n0,mac=52:54:00:12:34:56" \
    -boot "$boot" "$@"

i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 50 ] && vm_die "no monitor socket in $W"
    sleep 0.2
done
