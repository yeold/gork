#!/bin/sh
# Boot SunOS 4.1.4 on a QEMU SPARCstation 5 with the real SS-5 PROM.
#
#   testing/vm/sunos4/fetch.sh            media into $GORK_VM/sunos4
#   testing/vm/sunos4/up.sh i             boot the CD installer
#   testing/vm/sunos4/install.py          suninstall over the serial console
#   testing/vm/sunos4/up.sh               boot the installed system
#   testing/vm/sunos4/provision.sh        tools, gork, checks
#
# SS-5, 64 MB, boot ROM ss5.bin; disk on SCSI target 3 (2 GB qcow2), CD on
# target 6 (512-byte blocks, as SunOS expects), lance NIC on QEMU's user
# network (telnet on host 2324 once SunOS is up).  The console is ttya on
# $W/ser.sock (../lib/ser.py -> $W/ser.log, input $W/ser.in); QEMU's
# monitor is $W/mon.sock.  The PROM resets its NVRAM at every start and
# reads the Sun keyboard until input-device is ttya: mon.py types into
# that, then "reset" moves the console to ttya, where the PROM is at "ok".
# CD=$W/x.iso picks another CD; BOOT="boot -s" etc. overrides the PROM
# boot command; MEM overrides the 64 MB.
#
# QEMU's SS-5 hangs about half the time right after "dump on sd0b" with
# the CPU spinning in a kernel trap handler (seen with QEMU 7.2, 10.0 and
# 11.1, with any CPU model or memory size tried); a fresh start usually
# boots, so this retries until the guest reaches the requested prompt.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_QEMU_BIN=qemu-system-sparc
. "$here/../lib/vm.sh"
W=$(vm_root sunos4)
D=$W/dl
[ -f "$D/sunos414.iso" ] || vm_die "no $D/sunos414.iso: run $here/fetch.sh first"
mkdir -p "$W/xfer" "$W/shots"
if [ ! -f "$W/disk.qcow2" ]; then
    case $(vm_mode) in
    host) qemu-img create -f qcow2 "$W/disk.qcow2" 2G >/dev/null ;;
    podman) vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            qemu-img create -f qcow2 /vm/disk.qcow2 2G >/dev/null ;;
    esac
fi

if [ "$1" = i ]; then
    BOOT=${BOOT:-boot cdrom}
    CD=${CD:-$D/sunos414.iso}
    MARK=${MARK:-SunOS}
else
    BOOT=${BOOT:-boot disk}
    CD=${CD:-$D/sunos414.iso}
    MARK=${MARK:-login:}
fi

wait_ok() { # LOG PATTERN SECONDS
    log=$1 pat=$2 tmo=${3:-60} i=0
    while ! grep -q "$pat" "$log" 2>/dev/null; do
        i=$((i + 1))
        [ "$i" -gt "$tmo" ] && return 1
        sleep 1
    done
    return 0
}

attempt=0
while :; do
    attempt=$((attempt + 1))
    vm_stop sunos4 "$W"
    pkill -f "lib/ser.py $W/ser.sock" 2>/dev/null || true
    rm -f "$W/ser.sock" "$W/ser.log" "$W/ser.in" "$W/mon.sock"

    vm_qemu_start sunos4 "$W" \
        -machine SS-5 -m ${MEM:-64} -bios $D/ss5.bin -rtc base=localtime \
        -display none -nodefaults \
        -serial unix:$W/ser.sock,server=on,wait=on -serial null \
        -monitor unix:$W/mon.sock,server,nowait \
        -drive file=$W/disk.qcow2,if=scsi,bus=0,unit=3,media=disk \
        -device scsi-cd,channel=0,scsi-id=6,id=cdrom,drive=cdrom,physical_block_size=512 \
        -drive if=none,file=$CD,media=cdrom,id=cdrom \
        -netdev user,id=n0,hostfwd=tcp::2324-:23 -net nic,model=lance,netdev=n0

    i=0
    while [ ! -S "$W/ser.sock" ] || [ ! -S "$W/mon.sock" ]; do
        i=$((i + 1)); [ "$i" -gt 100 ] && vm_die "no QEMU sockets in $W"
        sleep 0.2
    done
    setsid python3 "$here/../lib/ser.py" "$W/ser.sock" "$W/ser.log" "$W/ser.in" \
        </dev/null >/dev/null 2>&1 &
    echo $! > "$W/ser.pid"

    ok=1
    # PROM on the Sun keyboard: wait for its "ok", switch input to ttya
    # and reset
    wait_ok "$W/ser.log" 'ok' 120 || ok=0
    if [ "$ok" = 1 ]; then
        python3 "$here/../lib/mon.py" "$W" -k 'setenv input-device ttya\n'
        sleep 1
        mark=$(wc -c < "$W/ser.log")
        python3 "$here/../lib/mon.py" "$W" -k 'reset\n'
        # ttya: the PROM comes up at "ok"; diag-switch? true would net-boot
        cat > "$W/boot.steps" <<EOF
wait-raw ok ?\$
send setenv diag-switch? false\r
wait-raw ok ?\$
send $BOOT\r
EOF
        EXPECT_SKIP=$mark EXPECT_TIMEOUT=${EXPECT_TIMEOUT:-180} \
            python3 "$here/../lib/expect.py" \
            "$W/ser.log" "$W/ser.in" "$W/boot.steps" || ok=0
    fi
    if [ "$ok" = 1 ]; then
        wait_ok "$W/ser.log" "$MARK" 70 && break
    fi
    echo "vm: SunOS boot stalled, retrying (attempt $attempt)" >&2
    [ "$attempt" -ge 6 ] && vm_die "SunOS did not reach '$MARK' in $attempt tries"
done
