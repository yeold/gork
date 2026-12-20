#!/bin/sh
# Boot NetBSD 11.0 virt68k on QEMU's m68k virt machine.  256 MB: with
# 1 GB the kernel panics at boot in rw_enter.  Serial console on
# $W/ser.sock ($W/ser.log through ../lib/ser.py), QEMU monitor on
# $W/mon.sock, virtio disk $W/nb.qcow2 (4 GB sparse raw), virtio net on
# QEMU's user network.
#
#   testing/vm/netbsd-virt68k/fetch.sh       media into $GORK_VM/netbsd-virt68k
#   testing/vm/netbsd-virt68k/up.sh i        boot the install ramdisk
#   testing/vm/netbsd-virt68k/install.py     drive sysinst on the serial line
#   testing/vm/netbsd-virt68k/up.sh          boot the installed system
#   testing/vm/netbsd-virt68k/provision.sh   build and check
#
# The kernel is loaded by QEMU (-kernel $W/dl/netbsd-GENERIC), so every
# boot asks four questions: root device (answer ld0a), then dump device,
# file system and init path (Enter takes the default).  up.sh answers
# them, and with "i" returns when sysinst's language menu is up; without
# it, it logs in on the serial console as root (gork123, which
# install.py sets) and returns at the shell prompt.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_QEMU_BIN=qemu-system-m68k
. "$here/../lib/vm.sh"
W=$(vm_root netbsd-virt68k)
D=$W/dl
[ -f "$D/netbsd-GENERIC" ] || vm_die "no $D/netbsd-GENERIC: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots"
if [ "$1" != i ] && [ ! -f "$W/nb.qcow2" ]; then
    vm_die "no $W/nb.qcow2: run 'up.sh i' and install.py first"
fi
if [ ! -f "$W/nb.qcow2" ]; then
    # a sparse raw 4 GB disk: no qemu-img needed
    dd if=/dev/zero of="$W/nb.qcow2" bs=1 count=0 seek=4G 2>/dev/null
fi
vm_stop netbsd-virt68k "$W"
pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
rm -f "$W/ser.sock" "$W/ser.log" "$W/ser.in"

if [ "$1" = i ]; then
    INIT="-initrd $D/inst-ramdisk.fs"
else
    INIT=
fi
vm_qemu_start netbsd-virt68k "$W" \
    -M virt -m 256M -display none \
    -serial unix:$W/ser.sock,server=on,wait=on \
    -monitor unix:$W/mon.sock,server,nowait \
    -drive file=$W/nb.qcow2,if=none,id=hd,format=raw \
    -device virtio-blk-device,drive=hd \
    -netdev user,id=n0,hostfwd=tcp::2332-:22 \
    -device virtio-net-device,netdev=n0 \
    -kernel $D/netbsd-GENERIC $INIT

i=0
while [ ! -S "$W/ser.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no serial socket at $W/ser.sock"
    sleep 0.2
done
setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
    </dev/null >/dev/null 2>&1 &
echo $! > "$W/ser.pid"

if [ "$1" = i ]; then
    vm_httpd_start "$W"
    cat > "$W/boot.steps" <<'EOF'
wait Installation messages in English
EOF
else
    cat > "$W/boot.steps" <<'EOF'
wait root device
send ld0a\r
wait dump device \(
send \r
wait file system \(
send \r
wait init path \(
send \r
wait login:
send root\r
wait Password:
send gork123\r
wait netbsd#
EOF
fi
EXPECT_TIMEOUT=${EXPECT_TIMEOUT:-300} python3 "$here/../lib/expect.py" \
    "$W/ser.log" "$W/ser.in" "$W/boot.steps"
