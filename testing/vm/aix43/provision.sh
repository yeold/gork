#!/bin/sh
# Put gork into a running AIX 4.3.3 VM, build it with the gcc 2.8.1 in
# the image (as xgcc, PATH=/usr/local/bin) and run the batch checks
# (testing/vmcheck.sh) in the guest.
#
#   testing/vm/aix43/fetch.sh       media into $GORK_VM/aix43/dl, once
#   testing/vm/aix43/up.sh          boot, "boot disk", login root
#   testing/vm/aix43/provision.sh   sources, build, checks
#
# The guest has no way to receive files over its serial console that keeps
# them intact (telnet uploads lose the tail), so the sources and the test
# files go in on an ISO (genisoimage in the QEMU container), swapped in
# through the QEMU monitor and mounted as /cdrom; the shell commands run
# on the serial console through ../lib/sh.py (root's ksh prompt is "# ").
# The AIX tar only reads v7 archives, hence --format=v7.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root aix43)
D=$W/dl
TAR=${1:-${VM_TARBALL:-}}
[ -S "$W/ser.sock" ] || vm_die "no AIX VM at $W: run $here/up.sh first"
mkdir -p "$W/xfer" "$W/shots"

S() { python3 "$here/../lib/sh.py" "$W/ser.log" "$W/ser.in" "$1" "${2:-600}"; }

echo "== sources on an ISO"
rm -rf "$W/xfer/gork"
mkdir -p "$W/xfer/gork/testing"
if [ -n "$TAR" ]; then
    cp "$TAR" "$W/xfer/gork/gsrc.tar"
else
    tar -C "$repo" --format=v7 -cf "$W/xfer/gork/gsrc.tar" \
        main.c relay.c relay.h mcp.c mcp.h tui.c tui.h acp.c acp.h \
        notui.c port.h cJSON/cJSON.c cJSON/cJSON.h
fi
cp "$repo/testing/vmcheck.sh" "$repo/testing/fakeapi.c" "$repo/testing/mcp.sh" \
    "$W/xfer/gork/testing/"
case $(vm_mode) in
host) genisoimage -quiet -r -o "$W/x.iso" "$W/xfer/gork" ;;
podman)
    vm_image
    podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
        genisoimage -quiet -r -o /vm/x.iso /vm/xfer/gork ;;
esac
case $(vm_mode) in
host) cdi=$W/x.iso ;;
podman) cdi=/vm/x.iso ;;
esac
python3 "$here/../lib/mon.py" "$W" change scsi0-cd2 "$cdi" >/dev/null

echo "== unpack"
S 'mkdir -p /w /cdrom; umount /cdrom 2>/dev/null; mount -v cdrfs -o ro /dev/cd0 /cdrom && cd /w && rm -rf src && mkdir src && cd src && tar xf /cdrom/gsrc.tar && cp -r /cdrom/testing . && ls'

echo "== build (gcc 2.8.1, a few minutes)"
# no `exit 1` here: the commands run in root's login shell, and exiting it
# logs the console out
S 'cd /w/src && PATH=/usr/local/bin:$PATH; export PATH; ok=1; for f in main relay tui mcp acp cJSON/cJSON; do echo "== $f"; xgcc -O -c $f.c || { ok=0; break; }; done; if [ $ok = 1 ]; then xgcc -o gork main.o relay.o tui.o mcp.o acp.o cJSON.o -lcurses -lm && ls -l gork && ./gork --version; fi' 1800

echo "== fakeapi"
S 'cd /w/src && PATH=/usr/local/bin:$PATH; export PATH; xgcc -O -o fakeapi testing/fakeapi.c && ls -l fakeapi' 900

echo "== checks"
S 'cd /w/src && sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' 1200
echo "provision: all vmcheck.sh checks passed"
