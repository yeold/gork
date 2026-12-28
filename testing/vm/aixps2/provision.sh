#!/bin/sh
# Put gork into the AIX PS/2 1.3 VM: build a floppy tar with the sources
# and guest-build.sh, boot the installed disk, log in on the console
# through 86Box's keyboard (key.sh), insert the floppy through the Media
# menu, extract and run the build and checks on the guest (MetaWare High C,
# testing/fakeapi.c over loopback, testing/vmcheck.sh), and read the result
# back from the floppy (the guest tars result.txt to /dev/rfd0; the host
# reads vm/fd0.img).
#
#   testing/vm/aixps2/fetch.sh      AIX PS/2 floppies, 86Box, ROMs
#   testing/vm/aixps2/up.sh i       blank 200 MB disk; install AIX (README)
#   testing/vm/aixps2/up.sh         boot the installed disk
#   testing/vm/aixps2/provision.sh  floppy, build, checks
#
# The guest has no working network (86Box has no Ethernet card AIX PS/2
# drives), so the floppy and the console keyboard are the only ways in.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root aixps2)
X=$W/xfer
M=$W/media
TAR=${1:-${VM_TARBALL:-}}
[ -d "$M/IBM AIX-PS2 1.3 (3.5)" ] || vm_die "no $M/IBM AIX-PS2 1.3 (3.5): run $here/fetch.sh first"
mkdir -p "$X" "$W/shots" "$W/tools"
rm -rf "$X/aixsrc"
mkdir -p "$X/aixsrc/gork/cJSON" "$X/aixsrc/gork/testing"
if [ -n "$TAR" ]; then
    rm -rf "$W/src"; mkdir -p "$W/src"
    tar xf "$TAR" -C "$W/src"
    src=$W/src
else
    src=$repo
fi
cp "$src/main.c" "$src/relay.c" "$src/relay.h" "$src/tui.c" "$src/tui.h" \
   "$src/mcp.c" "$src/mcp.h" "$src/acp.h" "$src/a2a.h" "$src/serline.h" \
   "$src/port.h" "$src/aixps2.c" "$X/aixsrc/gork/"
cp "$src/cJSON/cJSON.c" "$src/cJSON/cJSON.h" "$X/aixsrc/gork/cJSON/"
cp "$src/testing/fakeapi.c" "$src/testing/mcp.sh" "$src/testing/vmcheck.sh" \
   "$X/aixsrc/gork/testing/"
cp "$here/guest-build.sh" "$X/aixsrc/gork/"
tar cf "$X/in.tar" --format=v7 -C "$X/aixsrc" gork
size=$(wc -c < "$X/in.tar")
[ "$size" -le 1474560 ] || vm_die "the source tar is $size bytes: too big for one floppy"

echo "== boot the configured AIX PS/2 1.3"
rm -f "$W/shots/.last"
"$here/up.sh"
sleep 130

echo "== put the source floppy in drive A"
# overwrite the image in place (same inode, clearing any old result), then
# pick it from 86Box's Media > Floppy image history (only after the boot:
# the PS/2 BIOS hangs on a blank screen when a floppy is in the drive at
# power-on, and inserting it during the boot hangs it too)
python3 - "$X/in.tar" "$W/vm/fd0.img" <<'PY'
import sys
data = open(sys.argv[1], "rb").read()
f = open(sys.argv[2], "r+b")
f.seek(0); f.write(data); f.truncate(1474560); f.close()
PY
podman exec gork-vm-aixps2 sh -c 'w=$(xdotool search --name 86Box | head -1); xdotool windowactivate --sync $w 2>/dev/null; xdotool windowfocus --sync $w 2>/dev/null; xdotool mousemove 128 9 click 1; sleep 0.8; xdotool mousemove 200 31; sleep 0.3; xdotool mousemove 202 32; sleep 0.8; xdotool mousemove 560 109; sleep 0.3; xdotool click 1; sleep 0.5' >/dev/null

K() {
    "$here/key.sh" -t "$1"
    sleep 0.6
    "$here/key.sh" Return
    sleep 0.3
    "$here/key.sh" Return
    sleep "${2:-1}"
}
# The console cannot be read back in software, and keys typed while the
# PS/2 is still booting are lost: type the login and the whole
# extract-build-check line as one attempt, wait, and type it again if the
# guest has not written its result to the floppy yet.  A stray "root" at
# the shell prompt is harmless; an invalid login is simply asked again.
i=0
until grep -a -q 'PROVISION-END' "$W/vm/fd0.img" 2>/dev/null; do
    i=$((i + 1))
    [ "$i" -gt 30 ] && vm_die "timed out waiting for the checks (see $W/shots/)"
    K 'root' 2
    K 'mkdir /u/w' 1
    K 'cd /u/w' 1
    K 'tar xvf /dev/rfd0; cd gork; sh guest-build.sh' 1
    sleep 20
done
out=$(tar xOf "$W/vm/fd0.img" result.txt 2>/dev/null || true)
[ -n "$out" ] || out=$(sed -n '/PROVISION-BEGIN/,/PROVISION-END/p' "$W/vm/fd0.img" | tr -d '\000\r')
printf '%s\n' "$out"
if printf '%s\n' "$out" | grep -q 'all checks passed'; then
    echo "provision: all AIX PS/2 vmcheck.sh checks passed"
else
    vm_die "the guest's checks did not all pass"
fi
