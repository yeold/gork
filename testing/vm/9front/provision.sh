#!/bin/sh
# Put gork into a running 9front VM, build it with pcc (docs/build/plan9.md)
# and run the batch checks (testing/vmcheck.sh) in the guest.
#
#   testing/vm/9front/provision.sh [TARBALL]
#
# With no TARBALL (or VM_TARBALL), the tree's working copy is tarred up.
# Files reach the guest over HTTP: $W/xfer is served on the host's
# 127.0.0.1:8000 (or in the QEMU container), which the guest sees as
# 10.0.2.2:8000, and 9front's hget fetches them.  Run up.sh first; the
# guest comes to an rc prompt with its network up.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root 9front)
TAR=${1:-${VM_TARBALL:-}}

[ -S "$W/ser.sock" ] || vm_die "no 9front VM at $W: run $here/up.sh first"
mkdir -p "$W/xfer" "$W/home"
if [ -n "$TAR" ]; then
    cp "$TAR" "$W/xfer/gsrc.tar"
else
    tar -C "$repo" -cf "$W/xfer/gsrc.tar" \
        main.c relay.c relay.h mcp.c mcp.h acp.c acp.h a2a.c a2a.h \
        tui.c tui.h p9curses.c p9curses.h notui.c plan9.c port.h cJSON testing
fi
cp "$here/build.rc" "$here/check.rc" "$W/xfer/"
vm_httpd_start "$W"
sleep 1

rc() { python3 "$here/../lib/rc.py" "$W/ser.log" "$W/ser.in" "$1" "${2:-600}"; }
# Build: about a minute under TCG.
rc 'hget http://10.0.2.2:8000/build.rc | rc' 600
# Checks: fakeapi in the guest, vmcheck.sh under APE's psh.
rc 'hget http://10.0.2.2:8000/check.rc | rc' 900
# The TUI, driven from the host over the serial console.
python3 "$here/tuitest.py" || vm_die "9front TUI check failed"
