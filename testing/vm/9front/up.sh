#!/bin/sh
# Boot the 9front 11952 VM and bring it to an rc prompt on the serial
# console.
#
#   testing/vm/9front/fetch.sh        once, to get the image
#   testing/vm/9front/up.sh           boot, then network and prompt
#   testing/vm/9front/provision.sh    copy gork in, build, run the checks
#
# QEMU: pc machine, 1 GB, virtio disk and net (QEMU's user network: the
# guest is 10.0.2.15, the host 10.0.2.2), no display.  The serial console
# is a unix socket $W/ser.sock, logged to $W/ser.log by ../lib/ser.py and
# typed into through $W/ser.in; $W/mon.sock is the QEMU monitor.  The
# guest is at the "term%" rc prompt when up.sh returns.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root 9front)
[ -f "$W/9front.qcow2" ] || vm_die "no $W/9front.qcow2: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots"
vm_stop 9front "$W"
pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
rm -f "$W/ser.sock" "$W/mon.sock" "$W/ser.log" "$W/ser.in"

vm_qemu_start 9front "$W" \
    -m "${MEM:-1024}" -machine pc -smp "${SMP:-2}" \
    -display none -vga std \
    -monitor unix:$W/mon.sock,server,nowait \
    -serial unix:$W/ser.sock,server,nowait \
    -drive file=$W/9front.qcow2,if=virtio \
    -netdev user,id=n0 -device virtio-net-pci,netdev=n0

i=0
while [ ! -S "$W/ser.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no serial socket at $W/ser.sock"
    sleep 0.2
done
setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
    </dev/null >/dev/null 2>&1 &
echo $! > "$W/ser.pid"

# The boot prompts: bootargs (CR), user[glenda] (CR), then the rc prompt.
vm_wait "$W/ser.log" 'bootargs is' 120
printf '\r' > "$W/ser.in"
vm_wait "$W/ser.log" 'user\[glenda\]' 120
printf '\r' > "$W/ser.in"
vm_wait "$W/ser.log" 'term%' 120
python3 "$here/../lib/rc.py" "$W/ser.log" "$W/ser.in" \
    'ip/ipconfig; ip/ipconfig loopback /dev/null 127.1; cat /net/ndb | sed 1q' 90
