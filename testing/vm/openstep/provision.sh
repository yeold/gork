#!/bin/sh
# Put gork into the OPENSTEP 4.2 VM over telnet: mawk 1.3.3, ncurses 4.2,
# the TERM=NeXT terminfo entry, gork (cc -posix, nextstep.c) and
# testing/fakeapi.c, then run testing/vmcheck.sh in the guest.
#
#   testing/vm/openstep/fetch.sh      media, 86Box, ROMs, ncurses, mawk
#   testing/vm/openstep/up.sh i       blank disk; install OPENSTEP (README)
#   testing/vm/openstep/up.sh         boot the installed disk
#   testing/vm/openstep/provision.sh  upload, build, checks
#
# The disk is expected to have the installed system configured as the
# README says (text console, root/gork42, pcnetpci driver, rc.local
# network).  Files go in with uuencode over telnet (up.py); the telnet
# session runs /bin/sh (sh.py).  A cold boot takes about a minute and the
# first login about as long again (NetInfo timeouts).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root openstep)
D=$W/dl
X=$W/xfer
for f in Openstep-4.2-Intel-Developer.iso; do
    [ -f "$W/media/$f" ] || vm_die "no $W/media/$f: run $here/fetch.sh first"
done
command -v podman >/dev/null 2>&1 || vm_die "the OPENSTEP VM runs in podman (testing/vm/86box/Containerfile)"
mkdir -p "$X" "$W/shots" "$W/tools"

echo "== boot"
"$here/up.sh"

C=gork-vm-openstep
echo "== waiting for the telnet login"
ok=0
i=0
while [ "$i" -lt 24 ]; do
    if podman exec "$C" python3 /w/tools/sh.py 'echo READY' 300 2>/dev/null | grep -q READY; then
        ok=1
        break
    fi
    sleep 10
    i=$((i + 1))
done
[ "$ok" = 1 ] || vm_die "no telnet login on the guest: was OPENSTEP installed and configured per README.md?"

echo "== source tarball"
tar czf "$X/gsrc.tgz" --format=ustar -C "$repo" \
    main.c relay.c tui.c mcp.c nextstep.c port.h relay.h tui.h mcp.h acp.h \
    cJSON/cJSON.c cJSON/cJSON.h \
    testing/fakeapi.c testing/mcp.sh testing/vmcheck.sh
cp "$here/guest-build.sh" "$X/guest-build.sh"

have=$(podman exec "$C" python3 /w/tools/sh.py \
    'mkdir -p /usr/w; if [ -x /usr/local/bin/mawk ]; then echo mawk; fi; if [ -f /usr/local/lib/libncurses.a ]; then echo ncurses; fi' \
    300 2>/dev/null || true)
up() {
    echo "   upload $2"
    podman exec "$C" python3 /w/tools/up.py "$1" "$2" "${3:-1800}" >/dev/null
}
up /w/xfer/guest-build.sh /usr/w/guest-build.sh 120
up /w/xfer/gsrc.tgz /usr/w/gsrc.tgz 600
case "$have" in
*mawk*) ;;
*)
    echo "== uploading mawk 1.3.3"
    up /w/dl/mawk-1.3.3-20080909.tgz /usr/w/mawk-1.3.3-20080909.tgz 900 ;;
esac
case "$have" in
*ncurses*) ;;
*)
    echo "== uploading ncurses 4.2 (1.2 MB, about a minute over uuencode)"
    up /w/dl/ncurses-4.2.tar.gz /usr/w/ncurses-4.2.tar.gz 1800 ;;
esac

echo "== build (mawk/ncurses when missing, gork; several minutes)"
podman exec "$C" python3 /w/tools/sh.py 'cd /usr/w && sh guest-build.sh' 5400

echo "== checks (testing/vmcheck.sh)"
podman exec "$C" python3 /w/tools/sh.py \
    'cd /usr/w/gork && PATH=/usr/local/bin:$PATH sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' \
    1800
echo "provision: all OPENSTEP vmcheck.sh checks passed"
