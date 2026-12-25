#!/bin/sh
# Put gork into a running Dell UNIX SVR4 Issue 2.2 VM, build it with the
# system's cc (docs/build/svr4.md) and run the batch checks
# (testing/vmcheck.sh) in the guest.
#
#   testing/vm/svr4/fetch.sh        media into $GORK_VM/svr4/dfd, once
#   testing/vm/svr4/up.sh i; install.py   install the base system
#   testing/vm/svr4/up.sh           boot the disk, log in root
#   testing/vm/svr4/provision.sh    sources on a cpio floppy, build, checks
#
# The guest talks to its fake API on loopback (lo0 127.0.0.1), so no NIC
# driver is needed (Dell's /dev/eth0 has only WD80x3 and Intel drivers;
# QEMU emulates neither).  The sources, testing/ and two short shell
# scripts go in as a cpio archive on a 1.44 MB floppy (odc: SVR4 cpio
# reads it), swapped into floppy0 through the monitor; the commands run
# on the VGA console through console.py (lib/vmcon.py).  The console line
# discipline cuts long command lines, so the build and the checks are
# scripts; the scripts are run by sh, not sourced, so their exit only
# ends them and not root's login shell.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root svr4)
X=$W/xfer
[ -S "$W/mon.sock" ] || vm_die "no SVR4 VM at $W: run $here/up.sh first"
mkdir -p "$X" "$W/shots"

con() { python3 "$here/console.py" "$1" "${2:-300}"; }

echo "== sources on a cpio floppy"
rm -rf "$X/src"
mkdir -p "$X/src/cJSON" "$X/src/testing"
cp "$repo/main.c" "$repo/relay.c" "$repo/relay.h" "$repo/mcp.c" "$repo/mcp.h" \
   "$repo/tui.c" "$repo/tui.h" "$repo/acp.c" "$repo/acp.h" "$repo/svr40.c" \
   "$repo/notui.c" "$repo/port.h" "$X/src/"
cp "$repo/cJSON/cJSON.c" "$repo/cJSON/cJSON.h" "$X/src/cJSON/"
cp "$repo/testing/vmcheck.sh" "$repo/testing/fakeapi.c" "$repo/testing/mcp.sh" \
   "$X/src/testing/"
cat > "$X/src/build.sh" <<'EOF'
cd /home/gork/src || exit 1
for f in main relay tui mcp acp svr40 cJSON/cJSON; do
    echo "== $f"
    cc -Xa -O -DGORK_TUI -DGORK_MCP -c $f.c || exit 1
done
cc -o gork main.o relay.o tui.o mcp.o acp.o svr40.o cJSON.o \
    -lcurses -lsocket -lnsl -lm || exit 1
ls -l gork
./gork --version
EOF
cat > "$X/src/test.sh" <<'EOF'
cd /home/gork/src || exit 1
sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh > /tmp/vc.txt 2>&1
echo "VC=$?"
tail -14 /tmp/vc.txt
EOF
(cd "$X/src" && find . -type f | sed 's|^\./||' | cpio -o -H odc --quiet) \
    > "$W/src.img"
sz=$(wc -c < "$W/src.img")
[ "$sz" -le 1474560 ] || vm_die "the source cpio ($sz bytes) does not fit one floppy"
dd if=/dev/zero bs=1 count=$((1474560 - sz)) >> "$W/src.img" 2>/dev/null
python3 "$here/../lib/mon.py" "$W" change floppy0 /vm/src.img >/dev/null

echo "== unpack"
con 'ifconfig lo0 127.0.0.1 up; cd /; rm -rf /home/gork/src; mkdir -p /home/gork/src/cJSON /home/gork/src/testing'
con 'cd /home/gork/src; cpio -icdv < /dev/rfd0135ds18 | tail -3'

echo "== build (cc -Xa, a few minutes)"
con 'cd /home/gork/src && sh build.sh' 1200

echo "== fakeapi"
con 'cd /home/gork/src && cc -Xa -O -o fakeapi testing/fakeapi.c -lsocket -lnsl && ls -l fakeapi' 600

echo "== checks"
con 'cd /home/gork/src && sh test.sh' 1200
echo "provision: see above for the vmcheck.sh result"
