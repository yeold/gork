#!/bin/sh
# Boot OS/2 Warp 4.52 in QEMU.
#
#   testing/vm/os2/fetch.sh      media into $GORK_VM/os2/dl, once
#   testing/vm/os2/up.sh i       blank disk, boot the CD installer
#   testing/vm/os2/install.py    drive the text and graphical installer
#   testing/vm/os2/up.sh         boot the installed disk (text-mode CMD prompt)
#   testing/vm/os2/provision.sh  EMX, PDCurses, gork, checks
#
# QEMU: pc, 256 MB, pentium3, std VGA, IDE 0 $W/os2.qcow2, IDE 0 slave the
# boot CD (cd1.iso), IDE 1 master the installation CD (cd2.iso), a PCnet
# card on QEMU's user network, monitor on $W/mon.sock.  Warp 4.52 has no
# serial console; the installed system boots to a text-mode CMD.EXE
# (PROTSHELL=C:\OS2\CMD.EXE /K C:\STARTUP.CMD) on the VGA console, driven
# through lib/vmcon.py and gui.py (screendump, PS/2 mouse, sendkey).
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-os2-qemu}   # before vm.sh: it defaults it
. "$here/../lib/vm.sh"
W=$(vm_root os2)
D=$W/dl
[ -f "$D/cd1.iso" ] || vm_die "no $D/cd1.iso: run $here/fetch.sh first"
[ -f "$D/cd2.iso" ] || vm_die "no $D/cd2.iso (the install CD): run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots" "$W/tools"
vm_stop os2 "$W"
rm -f "$W/mon.sock" "$W/qemu.log" "$W/qemu.pid"

if [ "$(vm_mode)" = podman ]; then
    if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
        echo "vm: building $VM_IMAGE"
        podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
    fi
fi

if [ "${1:-}" = i ]; then
    shift
    rm -f "$W/os2.qcow2" "$W/floppy.img"
    case $(vm_mode) in
    host)
        qemu-img create -f qcow2 "$W/os2.qcow2" 500M >/dev/null
        if command -v mformat >/dev/null 2>&1; then
            mformat -C -i "$W/floppy.img" -f 1440 ::
        fi ;;
    podman)
        vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            qemu-img create -f qcow2 /vm/os2.qcow2 500M >/dev/null
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            mformat -C -i /vm/floppy.img -f 1440 :: ;;
    esac
    boot=d
else
    [ -f "$W/os2.qcow2" ] || vm_die "no $W/os2.qcow2: run $here/up.sh i and install.py first"
    boot=c
fi

if [ -f "$W/floppy.img" ]; then
    floppy="-drive file=$W/floppy.img,format=raw,if=floppy,index=0"
else
    floppy=""
fi
VM_QEMU_BIN=${VM_QEMU_BIN:-qemu-system-i386} vm_qemu_start os2 "$W" \
    -m "${MEM:-256}" -machine pc -cpu "${QCPU:-pentium3}" -rtc base=localtime \
    -display none -vga "${VGA:-std}" \
    -monitor "unix:$W/mon.sock,server,nowait" \
    -drive "file=$W/os2.qcow2,if=ide,index=0" \
    -drive "file=$D/cd1.iso,media=cdrom,if=ide,index=1" \
    -drive "file=$D/cd2.iso,media=cdrom,if=ide,index=2" \
    $floppy \
    -netdev "user,id=n0" \
    -device "${NIC:-pcnet},netdev=n0,mac=52:54:00:12:34:56" \
    -boot "$boot" "$@"

i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 50 ] && vm_die "no monitor socket in $W"
    sleep 0.2
done
