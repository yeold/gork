#!/bin/sh
# Boot QNX Neutrino 6.2.1 (Non-Commercial Edition) in QEMU.
#
#   testing/vm/qnx6/fetch.sh       media into $GORK_VM/qnx6/dl, once
#   testing/vm/qnx6/up.sh i        blank 2 GB disk, boot the CD installer
#   testing/vm/qnx6/install.py     drive the installer, uncheck Photon
#   testing/vm/qnx6/up.sh          boot the disk, log in root (text console)
#   testing/vm/qnx6/provision.sh   dev tools, network, gork, checks
#
# QEMU: pc, 256 MB, pentium3, IDE 0 $W/qnx.qcow2, CD on IDE 2, an ISA
# NE2000 at 0x300 IRQ 9 on QEMU's user network (telnet on 2326 inside the
# container/host); monitor on $W/mon.sock.  The installer is text-mode
# and driven through lib/vmcon.py; the first boot's graphical video
# dialog is clicked through the monitor (screendump, mouse_move,
# mouse_button).  With Photon unchecked the installed system boots to a
# text login; up.sh logs in as root (no password) and leaves a `#`
# prompt.  The installed system has no network configuration until
# provision.sh writes /etc/rc.d/rc.local (io-net NE2000, ifconfig, route,
# inetd) and reboots.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root qnx6)
D=$W/dl
[ -f "$D/qnx621.iso" ] || vm_die "no $D/qnx621.iso: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots" "$W/tools"
cp "$here/telnet.py" "$W/tools/telnet.py"
vm_stop qnx6 "$W"
rm -f "$W/mon.sock" "$W/qemu.log" "$W/qemu.pid"

if [ "${1:-}" = i ]; then
    rm -f "$W/qnx.qcow2"
    case $(vm_mode) in
    host) qemu-img create -f qcow2 "$W/qnx.qcow2" 2G >/dev/null ;;
    podman)
        vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            qemu-img create -f qcow2 /vm/qnx.qcow2 2G >/dev/null ;;
    esac
    boot=d
else
    [ -f "$W/qnx.qcow2" ] || vm_die "no $W/qnx.qcow2: run $here/up.sh i and install.py first"
    boot=c
fi

vm_qemu_start qnx6 "$W" \
    -m "${MEM:-256}" -machine pc -cpu "${QCPU:-pentium3}" -rtc base=localtime \
    -display none -vga "${VGA:-std}" \
    -monitor unix:$W/mon.sock,server,nowait \
    -drive file=$W/qnx.qcow2,if=ide,index=0 \
    -drive file=${CD:-$D/qnx621.iso},media=cdrom,if=ide,index=2 \
    -netdev user,id=n0,hostfwd=tcp::2326-:23 \
    -device "${NIC:-ne2k_isa},iobase=0x300,irq=9",netdev=n0 \
    -boot "$boot"

i=0
while [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no monitor socket in $W"
    sleep 0.2
done
[ "${1:-}" = i ] && exit 0

i=0
while ! python3 "$here/../lib/vga.py" "$W" 2>/dev/null | grep -q "login:"; do
    i=$((i + 1)); [ "$i" -gt 180 ] && vm_die "timed out waiting for text login:"
    sleep 1
done
python3 "$here/../lib/mon.py" "$W" -k 'root\n' >/dev/null
sleep 2
