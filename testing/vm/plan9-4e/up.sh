#!/bin/sh
# Boot the Plan 9 Fourth Edition VM.
#
#   up.sh install   boot the install CD (sdD0, plan9-serial.iso) with the
#                   distribution ISO (sdD1, plan9-dist.iso) and the target
#                   disk plan9.img (sdC0) attached, and stop at the boot
#                   menu; install.py drives the rest over the serial line.
#   up.sh           boot the installed plan9.img and return at the rc prompt.
#
# QEMU: pc machine, 512 MB, rtl8139 on QEMU's user network (guest 10.0.2.15,
# host 10.0.2.2), no display; serial on $W/ser.sock, logged to $W/ser.log
# by ../lib/ser.py and typed into through $W/ser.in.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root plan9-4e)
mkdir -p "$W/xfer"

if [ "$1" = install ]; then
    [ -f "$W/plan9-serial.iso" ] && [ -f "$W/plan9-dist.iso" ] || \
        vm_die "no ISOs in $W: run $here/fetch.sh first"
    if [ -f "$W/plan9.img" ] && \
       [ "$(od -An -tx1 -j 510 -N 2 "$W/plan9.img" 2>/dev/null | tr -d ' \n')" = 55aa ]; then
        # 9load on the CD scans sdC0 first: with an installed 9fat there it
        # reads that plan9.ini and boots the disk instead of the CD menu.
        vm_die "$W/plan9.img already has a boot sector: delete it to install fresh (up.sh without 'install' boots it)"
    fi
    [ -f "$W/plan9.img" ] || truncate -s 2G "$W/plan9.img"
else
    [ -f "$W/plan9.img" ] || vm_die "no $W/plan9.img: boot up.sh install and run install.py first"
fi

vm_stop plan9-4e "$W"
pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
rm -f "$W/ser.sock" "$W/mon.sock" "$W/ser.log" "$W/ser.in"

if [ "$1" = install ]; then
    vm_qemu_start plan9-4e "$W" \
        -m 512 -machine pc -smp 1 \
        -display none -vga std \
        -monitor unix:$W/mon.sock,server,nowait \
        -serial unix:$W/ser.sock,server,nowait \
        -drive file=$W/plan9.img,format=raw,if=ide,index=0 \
        -drive file=$W/plan9-serial.iso,media=cdrom,format=raw,if=ide,index=2 \
        -drive file=$W/plan9-dist.iso,media=cdrom,format=raw,if=ide,index=3 \
        -boot d \
        -netdev user,id=n0 -device rtl8139,netdev=n0
else
    vm_qemu_start plan9-4e "$W" \
        -m 512 -machine pc -smp 1 \
        -display none -vga std \
        -monitor unix:$W/mon.sock,server,nowait \
        -serial unix:$W/ser.sock,server,nowait \
        -drive file=$W/plan9.img,format=raw,if=ide,index=0 \
        -netdev user,id=n0 -device rtl8139,netdev=n0
fi

i=0
while [ ! -S "$W/ser.sock" ]; do
    i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no serial socket at $W/ser.sock"
    sleep 0.2
done
setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
    </dev/null >/dev/null 2>&1 &
echo $! > "$W/ser.pid"

if [ "$1" = install ]; then
    vm_wait "$W/ser.log" 'Selection:' 180
else
    # Installed disk: 9load reads the 9fat plan9.ini (console=0), the
    # installer's plan9.ini has no nobootprompt, so the kernel asks which
    # root to use (accept the default fossil) and which user (glenda);
    # then /rc/bin/termrc leaves an rc prompt on the serial console.
    vm_wait "$W/ser.log" 'root is from' 300
    printf '\r' > "$W/ser.in"
    vm_wait "$W/ser.log" 'user\[' 300
    printf 'glenda\r' > "$W/ser.in"
    vm_wait "$W/ser.log" 'term%' 300
fi
