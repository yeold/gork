#!/bin/sh
# Boot AIX 4.3.3 on QEMU's 40p (PReP) with the 40p Open Firmware ROM and
# the patched qemu-system-ppc 3.0.92 from the archive.org item.
#
#   testing/vm/aix43/fetch.sh       media into $GORK_VM/aix43/dl, once
#   testing/vm/aix43/up.sh          boot, "boot disk", login root
#   testing/vm/aix43/provision.sh   sources, build with xgcc, checks
#
# 40p, 128 MB (256 is refused), serial console on $W/ser.sock (logged to
# $W/ser.log by ../lib/ser.py, typed into through $W/ser.in), monitor on
# $W/mon.sock, pcnet NIC on QEMU's user network (guest 10.0.2.15, host
# 10.0.2.2; telnet on host 2334).  The firmware tries a network boot and
# then waits at its "ok" prompt after about a minute: up.sh types
# "boot disk", waits for the login prompt (about 10 minutes under TCG)
# and logs in as root (no password).  The disk is a qcow2 overlay on
# dl/disk0.vmdk so the fetched image stays untouched.
#
# The archive's qemu-system-ppc is a dynamically linked Linux binary; in
# podman mode it runs in the QEMU container (which has its libraries:
# libfdt1 and the Debian bookworm qemu dependencies).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root aix43)
D=$W/dl
[ -f "$D/disk0.vmdk" ] || vm_die "no $D/disk0.vmdk: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots"
vm_stop aix43 "$W"
pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
rm -f "$W/ser.sock" "$W/ser.log" "$W/ser.in" "$W/mon.sock"

# The disk overlay (copy-on-write, so the pristine vmdk is never written).
if [ ! -f "$W/disk.qcow2" ]; then
    case $(vm_mode) in
    host) qemu-img create -f qcow2 -b dl/disk0.vmdk -F vmdk "$W/disk.qcow2" >/dev/null ;;
    podman)
        vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            qemu-img create -f qcow2 -b dl/disk0.vmdk -F vmdk /vm/disk.qcow2 >/dev/null ;;
    esac
fi

case $(vm_mode) in
host)   VM_QEMU_BIN="$D/qemu-system-ppc" ;;
podman) VM_QEMU_BIN="/vm/dl/qemu-system-ppc" ;;
esac
export VM_QEMU_BIN

vm_qemu_start aix43 "$W" \
    -L "$D" -M 40p -m "${MEM:-128}" -bios "$D/q40pofw-serial.rom" \
    -serial unix:$W/ser.sock,server -monitor unix:$W/mon.sock,server,nowait \
    -vga none -nographic \
    -drive file=$W/disk.qcow2,format=qcow2,if=ide,index=0 \
    ${CD:+-cdrom $CD} \
    -device pcnet,netdev=ne -netdev user,id=ne,hostfwd=tcp::2334-:23

i=0
while [ ! -S "$W/ser.sock" ] || [ ! -S "$W/mon.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no QEMU sockets in $W"
    sleep 0.2
done
setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
    </dev/null >/dev/null 2>&1 &
echo $! > "$W/ser.pid"

cat > "$W/boot.steps" <<EOF
wait-raw Boot load failed\\s+ok
send boot disk\r
wait-raw Console login: 
send root\r
wait-raw \\n# 
EOF
EXPECT_TIMEOUT=${EXPECT_TIMEOUT:-1200} \
    python3 "$here/../lib/expect.py" "$W/ser.log" "$W/ser.in" "$W/boot.steps"
