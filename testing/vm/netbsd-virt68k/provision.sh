#!/bin/sh
# Put gork into the NetBSD 11.0 virt68k VM, build it natively, and run the
# checks.  Assumes up.sh (installed system, root shell in the serial
# console); starts it if the serial console is not there.
#
# No autoconf in the base sets: build by hand, with the same defines the
# configure would give (TUI, MCP, ACP, no A2A, Unicode).  The kernel and
# userland sets have gcc and ncurses; fakeapi.c and vmcheck.sh come from
# the working tree over HTTP (10.0.2.2:8000, the guest's ftp(1)).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root netbsd-virt68k)
mkdir -p "$W/xfer" "$W/shots"

S() { python3 "$here/../lib/sh.py" "$W/ser.log" "$W/ser.in" "$1" "${2:-300}"; }

if ! S 'echo up' 30 >/dev/null 2>&1; then
    echo "== boot and log in"
    "$here/up.sh"
fi

echo "== source"
if [ -n "${VM_TARBALL:-}" ]; then
    cp "$VM_TARBALL" "$W/xfer/gsrc.tar"
else
    tar -C "$repo" -cf "$W/xfer/gsrc.tar" --exclude=.git --exclude=out \
        --exclude='*.o' --exclude=__pycache__ --exclude=./gork \
        --exclude=./configure --exclude=./aclocal.m4 \
        --exclude=./Makefile.in --exclude=./Makefile .
fi
vm_httpd_start "$W"
sleep 1
S 'rm -rf /root/w && mkdir -p /root/w && cd /root/w && ftp -o gsrc.tar http://10.0.2.2:8000/gsrc.tar && tar xf gsrc.tar && ls main.c' 300

echo "== build"
S 'cd /root/w && cc -O2 -DGORK_TUI -DGORK_MCP -DGORK_ACP -DGORK_NO_A2A -DGORK_UNICODE -o gork main.c relay.c serline.c tui.c mcp.c acp.c cJSON/cJSON.c -lcurses -lterminfo -lm 2>&1 | tail -5; ls -l gork' 1200
S 'cd /root/w && cc -O -o fakeapi testing/fakeapi.c && ls -l fakeapi' 300

echo "== checks"
S 'cd /root/w && sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' 600
