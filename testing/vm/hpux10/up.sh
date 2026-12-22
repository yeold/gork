#!/bin/sh
# Boot HP-UX 10.20 on QEMU's B160L (PA-RISC 1.1) with a serial console.
#
#   testing/vm/hpux10/fetch.sh         media into $GORK_VM/hpux10/dl, once
#   testing/vm/hpux10/up.sh i          create a fresh disk, boot the CD installer
#   testing/vm/hpux10/install.py       drive the installer over the serial console
#   testing/vm/hpux10/up.sh            boot the installed disk, log in root
#   testing/vm/hpux10/provision.sh     cross-build gork, assemble, check
#
# QEMU: B160L, 512 MB, SCSI disk at ID 6 ($W/disk.img, raw 2 GB), CD at ID
# 2, tulip NIC on QEMU's user network (guest 10.0.2.15, host 10.0.2.2).
# The console is serial on $W/ser.sock, logged to $W/ser.log and typed
# into through $W/ser.in (../lib/ser.py); monitor on $W/mon.sock.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
VM_QEMU_BIN=qemu-system-hppa
W=$(vm_root hpux10)
D=$W/dl
[ -f "$D/cd1-2020.iso" ] || vm_die "no $D/cd1-2020.iso: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots"
vm_stop hpux10 "$W"
pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
rm -f "$W/ser.sock" "$W/ser.log" "$W/ser.in" "$W/mon.sock"

if [ "${1:-}" = i ]; then
    rm -f "$W/disk.img"
    if [ ! -f "$W/disk.img" ]; then
        case $(vm_mode) in
        host) qemu-img create -f raw "$W/disk.img" 2G >/dev/null ;;
        podman)
            vm_image
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
                qemu-img create -f raw /vm/disk.img 2G >/dev/null ;;
        esac
    fi
    boot=d
else
    [ -f "$W/disk.img" ] || vm_die "no $W/disk.img: run $here/up.sh i and install.py first"
    boot=c
fi

vm_qemu_start hpux10 "$W" \
    -M "${MACH:-hppa}" -m "${MEM:-512}" -nographic \
    -serial unix:$W/ser.sock,server=on,wait=on \
    -monitor unix:$W/mon.sock,server,nowait \
    -drive file=$W/disk.img,if=none,id=hd,format=raw \
    -device scsi-hd,drive=hd,bus=scsi.0,scsi-id=6,bootindex=0 \
    -drive file=${CD:-$D/cd1-2020.iso},if=scsi,index=2,media=cdrom \
    -nic user,model="${NIC:-tulip}" \
    -boot "$boot"

i=0
while [ ! -S "$W/ser.sock" ] || [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no QEMU sockets in $W"
    sleep 0.2
done
setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
    </dev/null >/dev/null 2>&1 &
echo $! > "$W/ser.pid"

[ "${1:-}" = i ] && exit 0

cat > "$W/boot.steps" <<EOF
wait-raw Console Login:
send root\\r
wait-raw \\n# 
send stty intr ^C; TERM=vt100; export TERM; stty rows 24 columns 80\\r
wait-raw \\n# 
EOF
EXPECT_TIMEOUT=${EXPECT_TIMEOUT:-600} \
    python3 "$here/../lib/expect.py" "$W/ser.log" "$W/ser.in" "$W/boot.steps"
