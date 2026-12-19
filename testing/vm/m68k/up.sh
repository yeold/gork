#!/bin/sh
# Boot Debian m68k in QEMU's q800 (Quadra 800, no Mac ROM: -kernel and
# -initrd from the tarball), serial console on $W/ser.sock.
#
#   testing/vm/m68k/fetch.sh     once, the ready VM from cdimage.debian.org
#   testing/vm/m68k/up.sh        boot; KARGS="init=/bin/bash" for a rescue boot
#   testing/vm/m68k/provision.sh the autologin, build deps, build, checks
#
# Q800, 1 GB, SONIC (dp83932) NIC on QEMU's user network (guest 10.0.2.15,
# host 10.0.2.2), -audiodev none (the machine's ASC wants a backend).
# $W/ser.log is the serial console (../lib/ser.py), $W/ser.in its input.
# With the drop-in provision.sh installs, ttyS0 autologins root; then this
# script returns at a root shell prompt.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_QEMU_BIN=qemu-system-m68k
. "$here/../lib/vm.sh"
W=$(vm_root m68k)
D=$W/debian-m68k
[ -f "$D/debian_m68k.qcow2" ] || vm_die "no $D/debian_m68k.qcow2: run $here/fetch.sh first"
vm_stop m68k "$W"
pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
rm -f "$W/ser.sock" "$W/ser.log" "$W/ser.in"
mkdir -p "$W/xfer" "$W/shots"

# The MAS reports 1000M but needs 1000; the tarball's script says 1000M.
vm_qemu_start m68k "$W" \
    -M q800 -m 1000 -audiodev none,id=snd0 -display none \
    -serial unix:$W/ser.sock,server,nowait \
    -monitor unix:$W/mon.sock,server,nowait \
    -drive file=$D/debian_m68k.qcow2,format=qcow2 \
    -drive file=$D/debian_m68k-swap.qcow2,format=qcow2 \
    -kernel $D/vmlinux-6.12.25-m68k \
    -initrd $D/initrd.img-6.12.25-m68k \
    -append "root=/dev/sda2 rw console=ttyS0 ${KARGS:-}" \
    -net nic,model=dp83932,addr=08:00:07:12:34:89 -net user

i=0
while [ ! -S "$W/ser.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no serial socket at $W/ser.sock"
    sleep 0.2
done
setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
    </dev/null >/dev/null 2>&1 &
echo $! > "$W/ser.pid"

# A rescue boot (init=/bin/bash) has no systemd: wait for bash's prompt.
# A normal boot reaches the autologin root shell on ttyS0.
if [ "${KARGS:-}" = init=/bin/bash ]; then
    vm_wait "$W/ser.log" 'root@.*# ' 240
else
    vm_wait "$W/ser.log" 'debian-m68k' 240
    printf '\r' > "$W/ser.in"
    vm_wait "$W/ser.log" '# ' 120
fi
