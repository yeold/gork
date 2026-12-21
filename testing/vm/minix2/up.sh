#!/bin/sh
# Boot Minix 2.0.4 (i386) in QEMU.
#
#   testing/vm/minix2/fetch.sh         the media, once
#   testing/vm/minix2/up.sh i          boot the installation floppy (install.py drives it)
#   testing/vm/minix2/install.py       partitions, installs the skeleton, halts
#   testing/vm/minix2/up.sh            boot the installed disk, log in root
#   testing/vm/minix2/provision.sh     sets, gork, checks
#
# QEMU: pc machine, 32 MB, 486, IDE 0 $W/disk.img (raw, 100 MB); the
# installation floppy on fd0 (boot144.img: ROOT.MNX padded to 1.44 MB)
# with ROOT.MNX and USR.MNX as raw IDE disks 1 and 2 for install.py.
# NE2000 (ne2k_isa) at 0x300 IRQ 9 on QEMU's user network (guest
# 10.0.2.15, host 10.0.2.2), host port 2323 forwarded to the guest's 7.
# Monitor on $W/mon.sock; the console is VGA text (no serial getty):
# typed with lib/mon.py sendkey and read back with lib/vga.py
# (pmemsave of 0xB8000).  A normal boot waits for the boot monitor's
# menu, starts Minix, waits for the login prompt and logs in as root
# (no password).  HDB/HDC/HDD=FILE (in $W/dl) attach more raw disks as
# IDE 1..3: the TAZ sets, unpacked by provision.sh.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root minix2)
D=$W/dl
[ -f "$D/ROOT.MNX" ] || vm_die "no $D/ROOT.MNX: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots" "$W/tools"
vm_stop minix2 "$W"
rm -f "$W/mon.sock" "$W/qemu.log" "$W/qemu.pid" "$W/vga.bin"
case $(vm_mode) in
host)   MONPFX=$W ;;
podman) MONPFX=/vm ;;
esac
V() { python3 "$here/../lib/vga.py" "$W"; }
S() { python3 "$here/../lib/mon.py" "$W" -k "$1"; }
scrwait() { # PATTERN SECONDS
    pat=$1 tmo=${2:-120} i=0
    while ! V 2>/dev/null | grep -q "$pat"; do
        i=$((i + 1))
        if [ "$i" -gt "$tmo" ]; then
            V 2>/dev/null || true
            vm_die "timed out waiting for '$pat' on the VGA screen"
        fi
        sleep 1
    done
}

if [ "${1:-}" = i ]; then
    [ -f "$W/boot144.img" ] || vm_die "no $W/boot144.img: run $here/fetch.sh first"
    if [ ! -f "$W/disk.img" ]; then
        case $(vm_mode) in
        host) qemu-img create -f raw "$W/disk.img" 100M >/dev/null ;;
        podman) vm_image
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
                qemu-img create -f raw /vm/disk.img 100M >/dev/null ;;
        esac
    fi
    vm_qemu_start minix2 "$W" \
        -m "${MEM:-32}" -machine pc -cpu 486 -rtc base=localtime \
        -display none -vga std \
        -monitor unix:$W/mon.sock,server,nowait \
        -drive file=$W/disk.img,format=raw,if=ide,index=0 \
        -drive file=$D/ROOT.MNX,format=raw,if=ide,index=1 \
        -drive file=$D/USR.MNX,format=raw,if=ide,index=2 \
        -global isa-fdc.fdtypeA=144 \
        -drive file=$W/boot144.img,format=raw,if=floppy,index=0 \
        -netdev user,id=n0,hostfwd=tcp::2323-:7 \
        -device ${NIC:-ne2k_isa},netdev=n0,iobase=0x300,irq=9 \
        -boot a
else
    [ -f "$W/disk.img" ] || vm_die "no installed disk $W/disk.img: run up.sh i and install.py first"
    # pad FILE to a whole number of 16-head 63-sector cylinders: Minix's
    # at_wini sizes a disk from the CHS geometry QEMU reports (QEMU uses
    # 16x63 and rounds the cylinder count down), so a raw file whose
    # length is not a multiple of 516096 bytes loses its last sectors
    pad() {
        src=$D/$1 dst=$D/$1.pad
        if [ ! -f "$dst" ] || [ "$src" -nt "$dst" ]; then
            sz=$(wc -c < "$src")
            n=$(( (516096 - sz % 516096) % 516096 ))
            cp "$src" "$dst.part"
            [ "$n" -gt 0 ] && dd if=/dev/zero bs=1 count="$n" >> "$dst.part" 2>/dev/null
            mv "$dst.part" "$dst"
        fi
        echo "$dst"
    }
    disks="-drive file=$W/disk.img,format=raw,if=ide,index=0"
    [ -n "${HDB:-}" ] && disks="$disks -drive file=$(pad "$HDB"),format=raw,if=ide,index=1"
    [ -n "${HDC:-}" ] && disks="$disks -drive file=$(pad "$HDC"),format=raw,if=ide,index=2"
    [ -n "${HDD:-}" ] && disks="$disks -drive file=$(pad "$HDD"),format=raw,if=ide,index=3"
    vm_qemu_start minix2 "$W" \
        -m "${MEM:-32}" -machine pc -cpu 486 -rtc base=localtime \
        -display none -vga std \
        -monitor unix:$W/mon.sock,server,nowait \
        $disks \
        -netdev user,id=n0,hostfwd=tcp::2323-:7 \
        -device ${NIC:-ne2k_isa},netdev=n0,iobase=0x300,irq=9 \
        -boot c
fi

i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no monitor socket at $W/mon.sock"
    sleep 0.2
done

if [ "${1:-}" = i ]; then
    exit 0
fi

# Boot monitor menu ("= Start Minix"): start it, then log in.
scrwait "Start Minix" 30
S '=\n'
sleep 1
if ! V | grep -q "Minix 2.0.4"; then
    S '\n'
fi
scrwait "login:" 120
S 'root\n'
sleep 2
