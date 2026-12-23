#!/bin/sh
# Boot BeOS 5 PE Max Edition on $GORK_VM/beos/disk.img.
#   up.sh i   reset disk.img from dl/maxfix.img first (fresh install)
#   up.sh     boot the configured disk
# BeOS will not boot this disk by its own boot code; the Max boot floppy
# (dl/boot.img) is the boot device, so -boot a stays.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-beos-qemu}   # before vm.sh: it defaults it
. "$here/../lib/vm.sh"
W=$(vm_root beos)
D=$W/dl
fresh=0
if [ "$1" = i ]; then fresh=1; shift; fi
[ -f "$D/maxfix.img" ] || vm_die "no $D/maxfix.img: run $here/fetch.sh first"
mkdir -p "$W" "$W/xfer" "$W/tools"
cp "$here/sh.py" "$here/gui.py" "$W/tools/"
if [ $fresh = 1 ] || [ ! -f "$W/disk.img" ]; then
    rm -f "$W/disk.img"
    cp --reflink=auto "$D/maxfix.img" "$W/disk.img" 2>/dev/null || \
        cp "$D/maxfix.img" "$W/disk.img"
fi

if [ "$(vm_mode)" = podman ]; then
    if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
        echo "vm: building $VM_IMAGE"
        podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
    fi
fi

rm -f "$W/mon.sock" "$W/ser.sock"
VM_QEMU_BIN=qemu-system-i386 vm_qemu_start beos "$W" \
    -m 256 -machine pc -cpu pentium2 -rtc base=localtime \
    -display none -serial "unix:$W/ser.sock,server,nowait" -vga std \
    -monitor "unix:$W/mon.sock,server,nowait" \
    -drive "file=$W/disk.img,format=raw,if=ide,index=0" \
    -drive "file=$D/max.iso,media=cdrom,if=ide,index=2" \
    -drive "file=$D/boot.img,format=raw,if=floppy,index=0" \
    -netdev "user,id=n0,hostfwd=tcp::2325-:23" \
    -device rtl8139,netdev=n0 -boot a "$@"
i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1))
    [ "$i" -gt 50 ] && vm_die "no monitor socket"
    sleep 0.2
done
