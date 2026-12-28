#!/bin/sh
# Put gork into the NeXTSTEP 3.3 VM: build a data ISO with the sources,
# mawk and ncurses, boot the installed disk, type the mount and build
# commands on the console through 86Box's keyboard (key.sh), and read the
# result from the guest's COM1 (86Box File (COM) device -> $W/ser.out).
#
#   testing/vm/next33/fetch.sh      media, 86Box, ROMs, ncurses, mawk
#   testing/vm/next33/up.sh i       blank disk; install NeXTSTEP (README)
#   testing/vm/next33/up.sh         boot the installed disk
#   testing/vm/next33/provision.sh  data ISO, build, checks
#
# The disk is expected to have the installed system configured as the
# README says (text console, root with no password, mawk and ncurses in
# /usr/local or built here from the ISO).  The guest has no working
# network (its SMC16 driver gets no TCP through 86Box's SLiRP), so the
# only ways in are the data CD and the console keyboard.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root next33)
X=$W/xfer
M=$W/media
TAR=${1:-${VM_TARBALL:-}}
[ -f "$M/developer.iso" ] || vm_die "no $M/developer.iso: run $here/fetch.sh first"
mkdir -p "$X" "$M" "$W/shots" "$W/tools"
rm -rf "$X"
mkdir -p "$X"

if [ -n "$TAR" ]; then
    rm -rf "$W/src"
    mkdir -p "$W/src"
    tar xf "$TAR" -C "$W/src"
    src=$W/src
else
    src=$repo
fi
tar cf "$X/gsrc.tar" --format=ustar -C "$src" \
    main.c relay.c tui.c mcp.c nextstep.c port.h relay.h tui.h mcp.h \
    acp.h a2a.h serline.h \
    cJSON/cJSON.c cJSON/cJSON.h \
    testing/fakeapi.c testing/mcp.sh testing/vmcheck.sh
cp "$W/dl/mawk-1.3.3-20080909.tgz" "$X/mawk.tgz"
cp "$W/dl/ncurses-4.2.tar.gz" "$X/nc42.tgz"
cp "$here/guest-build.sh" "$X/guest.sh"

if command -v genisoimage >/dev/null 2>&1; then
    genisoimage -quiet -V CDROM -o "$M/data.iso" "$X"
else
    VM_IMAGE=${VM_IMAGE:-gork-vm-qemu}
    if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
        podman build -q -t "$VM_IMAGE" -f "$here/../lib/Containerfile.qemu" "$here/../lib" >/dev/null
    fi
    podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
        genisoimage -quiet -V CDROM -o /vm/media/data.iso /vm/xfer
fi

rm -f "$W/ser.out" "$W/shots/.last"
: > "$W/ser.in"

echo "== boot the configured NeXTSTEP 3.3"
"$here/up.sh"
# The NeXT console keeps the boot log on screen, so wait for the screen to
# stop changing for a good while: the login prompt sits still, while typing
# keys during PS2Controller registration hangs it.
"$here/waitscreen.sh" login.png 300 40 >/dev/null 2>&1 || true
sleep 2

K() {
    "$here/key.sh" -t "$1"
    sleep 0.6
    "$here/key.sh" Return
    sleep 0.3
    "$here/key.sh" Return
    sleep "${2:-1}"
}
# Keys typed while the kernel is still registering devices are lost, and
# there is no way to read the console prompt back in software.  Type the
# whole login-and-start sequence, wait for the guest to report
# PROVISION-START on COM1, and repeat the sequence if it did not.
i=0
while ! grep -q 'PROVISION-START' "$W/ser.out" 2>/dev/null; do
    i=$((i + 1))
    [ "$i" -gt 20 ] && vm_die "the guest never started the build (see $W/shots/)"
    K 'root' 3
    K 'exec /bin/sh' 1
    K 'mkdir /usr/w /cd1' 1
    K 'cd /usr/filesystems/CDROM.fs; ./CDROM.util -m sd1h /cd1' 2
    K 'sh /cd1/guest.sh' 1
    sleep 10
done
echo "== build and checks (several minutes)"

echo "== wait for the result on COM1"
i=0
until grep -q 'PROVISION-END' "$W/ser.out" 2>/dev/null; do
    i=$((i + 1))
    [ "$i" -gt 7200 ] && vm_die "timed out waiting for the checks (see $W/shots/ and $W/ser.out)"
    sleep 1
done
sed -n '/PROVISION-BEGIN/,/PROVISION-END/p' "$W/ser.out" | tr -d '\r'
if sed -n '/PROVISION-BEGIN/,/PROVISION-END/p' "$W/ser.out" | grep -q 'all checks passed'; then
    echo "provision: all NeXTSTEP vmcheck.sh checks passed"
else
    vm_die "the guest's checks did not all pass"
fi
