#!/bin/sh
# Boot Dell UNIX SVR4 Issue 2.2 in QEMU.
#
#   testing/vm/svr4/fetch.sh         the media into $GORK_VM/svr4/dfd, once
#   testing/vm/svr4/up.sh i          boot the installation floppy (install.py drives it)
#   testing/vm/svr4/up.sh n          boot the installed disk, start QEMU only
#   testing/vm/svr4/install.py       disks, base floppies, network form, setup
#   testing/vm/svr4/up.sh            boot the installed disk, log in root
#   testing/vm/svr4/provision.sh     sources on a cpio floppy, build, checks
#
# QEMU (pc, 16 MB, 486): IDE 0 $W/disk.img (raw, 400 MB), floppy A
# (boot.img; install.py and provision.sh swap it with `change floppy0`),
# an NE2000 (the installer's network form expects a card; the tests use
# loopback), monitor on $W/mon.sock, VGA text console driven through
# lib/vmcon.py (sendkey; screen read at the CRTC start address).
#   up.sh i  boots from boot.img and stops at "Insert the SYSTEM
#            diskette"; install.py takes over.
#   up.sh    boots from the disk, waits for "Console Login:", types root
#            (no password) and leaves a root ksh prompt (/ #).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root svr4)
[ -f "$W/dfd/boot.img" ] || vm_die "no $W/dfd/boot.img: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots"
vm_stop svr4 "$W"
rm -f "$W/mon.sock" "$W/vga.bin"
if [ "${1:-}" = i ]; then
    if [ -f "$W/disk.img" ]; then rm -f "$W/disk.img"; fi
    boot=a
else
    [ -f "$W/disk.img" ] || vm_die "no $W/disk.img: run up.sh i and install.py first"
    boot=c
fi
if [ ! -f "$W/disk.img" ]; then
    case $(vm_mode) in
    host) qemu-img create -f raw "$W/disk.img" 400M >/dev/null ;;
    podman) vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            qemu-img create -f raw /vm/disk.img 400M >/dev/null ;;
    esac
fi
vm_qemu_start svr4 "$W" \
    -m "${MEM:-16}" -machine pc -cpu 486 -rtc base=localtime \
    -display none -vga std \
    -monitor unix:$W/mon.sock,server,nowait \
    -global isa-fdc.fdtypeA=144 \
    -drive file=$W/dfd/boot.img,if=floppy,index=0,format=raw \
    -drive file=$W/disk.img,if=ide,index=0,format=raw \
    -netdev user,id=n0 -device ne2k_isa,iobase=0x300,irq=3,netdev=n0 \
    -boot $boot
i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no monitor socket at $W/mon.sock"
    sleep 0.2
done
[ "${1:-}" = i ] || [ "${1:-}" = n ] && exit 0

i=0
while ! python3 "$here/../lib/vga.py" "$W" 2>/dev/null | grep -q "Console Login:"; do
    i=$((i + 1)); [ "$i" -gt 120 ] && vm_die "timed out waiting for Console Login:"
    sleep 1
done
python3 "$here/../lib/mon.py" "$W" -k 'root\n'
sleep 3
