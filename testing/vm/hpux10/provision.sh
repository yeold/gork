#!/bin/sh
# Build gork for HP-UX 10.20 and run the batch checks in the guest.
#
#   testing/vm/hpux10/fetch.sh          media, once
#   testing/vm/hpux10/up.sh i; install.py   install HP-UX 10.20
#   testing/vm/hpux10/up.sh             boot the disk, log in root
#   testing/vm/hpux10/provision.sh      sysroot, cross compiler, build, checks
#
# There is no usable C compiler on HP-UX 10.20 (the bundled cc is K&R),
# so gork is cross-compiled to PA-RISC assembly on the host (gcc 12.4,
# docs/build/hpux.md) against the guest's /usr/include copied out onto a
# raw tar disk, and HP-UX's own as/cc assemble and link it inside the
# guest.  The sources stay on the host: only the .s files, vmcheck.sh,
# fakeapi.s and mcp.sh go into the guest, on a cdfs ISO swapped into the
# CD drive through the QEMU monitor (10.20's cdfs ignores Rock Ridge, so
# names arrive 8.3 lower case).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root hpux10)
D=$W/dl
X=$W/xfer
TAR=${1:-${VM_TARBALL:-}}
[ -f "$D/cd1-2020.iso" ] || vm_die "no $D/cd1-2020.iso: run $here/fetch.sh first"
mkdir -p "$X" "$W/shots"

M() { python3 "$here/../lib/mon.py" "$W" "$@"; }
S() { python3 "$here/../lib/sh.py" "$W/ser.log" "$W/ser.in" "$1" "${2:-600}"; }

# Probe the console (a socket file can outlive the VM); boot if needed.
if ! S 'echo up' 30 >/dev/null 2>&1; then
    echo "== booting the installed HP-UX"
    "$here/up.sh"
fi

# /usr/include from the guest, on a raw tar disk hot-plugged as SCSI ID 5.
if [ ! -d "$W/sysroot/usr/include" ]; then
    echo "== sysroot headers from the guest"
    [ -f "$W/xfer.img" ] || truncate -s 16M "$W/xfer.img"
    case $(vm_mode) in host) xf=$W/xfer.img ;; podman) xf=/vm/xfer.img ;; esac
    M "drive_add 0 if=none,id=xf,file=$xf,format=raw" >/dev/null
    M "device_add scsi-hd,drive=xf,bus=scsi.0,scsi-id=5,id=xfd" >/dev/null
    S 'ioscan -fnC disk >/dev/null; insf -e >/dev/null 2>&1; ls /dev/rdsk/c0t5d0' 120
    S 'cd /usr && tar cf /dev/rdsk/c0t5d0 include; echo TAR-DONE' 600
    chmod -R u+rwX "$W/sysroot" 2>/dev/null || true
    rm -rf "$W/sysroot"
    mkdir -p "$W/sysroot/usr"
    tar --no-same-permissions -xf "$W/xfer.img" -C "$W/sysroot/usr"
    chmod -R u+rwX "$W/sysroot"
    [ -f "$W/sysroot/usr/include/curses_colr/curses.h" ] || \
        vm_die "the guest's headers are not in $W/sysroot"
fi

[ -x "$W/cross/bin/hppa1.1-hp-hpux10.20-gcc" ] || "$here/build-cross.sh"
G=$W/cross/bin/hppa1.1-hp-hpux10.20-gcc
I=$W/cross/lib/gcc/hppa1.1-hp-hpux10.20/12.4.0/include

echo "== sources and cross-compile to assembly"
rm -rf "$X/gork"
mkdir -p "$X/gork"
if [ -n "$TAR" ]; then
    rm -rf "$X/src"; mkdir -p "$X/src"
    tar xf "$TAR" -C "$X/src"
    cp "$X/src/main.c" "$X/src/relay.c" "$X/src/relay.h" "$X/src/mcp.c" \
       "$X/src/mcp.h" "$X/src/tui.c" "$X/src/tui.h" "$X/src/acp.h" \
       "$X/src/notui.c" "$X/src/port.h" "$X/gork/"
    mkdir -p "$X/gork/cJSON" "$X/gork/testing"
    cp "$X/src/cJSON/cJSON.c" "$X/src/cJSON/cJSON.h" "$X/gork/cJSON/"
    cp "$X/src/testing/vmcheck.sh" "$X/src/testing/fakeapi.c" "$X/src/testing/mcp.sh" \
       "$X/gork/testing/"
else
    cp "$repo/main.c" "$repo/relay.c" "$repo/relay.h" "$repo/mcp.c" \
       "$repo/mcp.h" "$repo/tui.c" "$repo/tui.h" "$repo/acp.h" \
       "$repo/notui.c" "$repo/port.h" "$X/gork/"
    mkdir -p "$X/gork/cJSON" "$X/gork/testing"
    cp "$repo/cJSON/cJSON.c" "$repo/cJSON/cJSON.h" "$X/gork/cJSON/"
    cp "$repo/testing/vmcheck.sh" "$repo/testing/fakeapi.c" "$repo/testing/mcp.sh" \
       "$X/gork/testing/"
fi
for f in main relay tui mcp; do
    echo "== $f.s"
    "$G" -O2 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -mno-gas -std=gnu89 \
        -nostdinc -isystem "$I" \
        -isystem "$W/sysroot/usr/include/curses_colr" \
        -isystem "$W/sysroot/usr/include" -I"$X/gork" \
        -S "$X/gork/$f.c" -o "$X/gork/$f.s"
done
echo "== cJSON.s"
"$G" -O2 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -mno-gas -std=gnu89 \
    -nostdinc -isystem "$I" \
    -isystem "$W/sysroot/usr/include/curses_colr" \
    -isystem "$W/sysroot/usr/include" -I"$X/gork" \
    -S "$X/gork/cJSON/cJSON.c" -o "$X/gork/cjson.s"
echo "== fakeapi.s"
"$G" -O2 -mno-gas -std=gnu89 -nostdinc -isystem "$I" \
    -isystem "$W/sysroot/usr/include" -I"$X/gork" \
    -S "$X/gork/testing/fakeapi.c" -o "$X/gork/fakeapi.s"
cp "$X/gork/testing/vmcheck.sh" "$X/gork/vmcheck.sh"
cp "$X/gork/testing/mcp.sh" "$X/gork/mcp.sh"
rm -rf "$X/gork/cJSON" "$X/gork/testing"
rm -f "$X/gork/main.c" "$X/gork/relay.c" "$X/gork/relay.h" "$X/gork/mcp.c" \
    "$X/gork/mcp.h" "$X/gork/tui.c" "$X/gork/tui.h" "$X/gork/acp.h" \
    "$X/gork/notui.c" "$X/gork/port.h"
cat > "$X/gork/unpack.sh" <<'EOF'
cd /gk || exit 1
rm -f *.s *.o gork fakeapi m.c
cp /cdrom/*.s . || exit 1
mv cjson.s cJSON.s
cp /cdrom/vmcheck.sh /cdrom/mcp.sh .
chmod +x mcp.sh
ls
EOF
cat > "$X/gork/build.sh" <<'EOF'
cd /gk || exit 1
for f in main relay tui mcp cJSON fakeapi; do
    /usr/ccs/bin/as -o $f.o $f.s || exit 1
done
echo "__main(){}" > m.c
cc -c m.c || exit 1
cc -o gork main.o relay.o tui.o mcp.o cJSON.o m.o -lcur_colr -lm || exit 1
cc -o fakeapi fakeapi.o m.o -lnsl_s -lm || exit 1
ls -l gork fakeapi
./gork --version
EOF
cat > "$X/gork/test.sh" <<'EOF'
cd /gk || exit 1
sh vmcheck.sh ./gork ./fakeapi ./mcp.sh
echo "VC=$?"
EOF

echo "== ISO with the assembly and tests"
case $(vm_mode) in
host) genisoimage -quiet -r -o "$W/x.iso" "$X/gork" ;;
podman)
    vm_image
    podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
        genisoimage -quiet -r -o /vm/x.iso /vm/xfer/gork ;;
esac
case $(vm_mode) in host) cdi=$W/x.iso ;; podman) cdi=/vm/x.iso ;; esac
M "change scsi0-cd2 $cdi" >/dev/null

echo "== unpack and assemble in the guest"
S 'mkdir -p /gk /cdrom' 120
S 'umount /cdrom 2>/dev/null; mount -F cdfs -o ro,cdcase /dev/dsk/c0t2d0 /cdrom' 120
S 'cd /gk && sh /cdrom/unpack.sh' 300
S 'cd /gk && sh /cdrom/build.sh' 1200

echo "== checks"
S 'cd /gk && sh /cdrom/test.sh' 1200
echo "provision: all vmcheck.sh checks passed"
