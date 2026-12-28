#!/bin/sh
# Put gork into the Mac OS X 10.4 Tiger VM over ssh: upload the sources,
# build with the system cc 4.0 and ncurses, build testing/fakeapi.c, and run
# testing/vmcheck.sh.
#
#   testing/vm/tiger/fetch.sh      the 10.4 DVD (.toast)
#   testing/vm/tiger/up.sh i       blank disk, boot the DVD; install per README
#   testing/vm/tiger/up.sh         boot the installed disk
#   testing/vm/tiger/provision.sh  upload, build, checks
#
# The disk is expected to have the installed system configured as the
# README says (account gork/gork123, sshd loaded, Xcode Tools installed,
# $W/id_tiger.pub in the gork account's authorized_keys).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-tiger-qemu}
export VM_IMAGE
. "$here/../lib/vm.sh"
W=$(vm_root tiger)
TAR=${1:-${VM_TARBALL:-}}
[ -f "$W/disk.qcow2" ] || vm_die "no $W/disk.qcow2: run up.sh i (and install Tiger per README.md)"
[ -f "$W/id_tiger" ] || vm_die "no $W/id_tiger: run up.sh once (it makes the key) and put its .pub in the guest"

if ! "$here/g.sh" 'echo READY' 2>/dev/null | grep -q READY; then
    echo "== boot the configured Tiger"
    "$here/up.sh"
fi

echo "== waiting for ssh"
ok=0
i=0
while [ "$i" -lt 120 ]; do
    if "$here/g.sh" 'echo READY' 2>/dev/null | grep -q READY; then ok=1; break; fi
    sleep 5
    i=$((i + 1))
done
[ "$ok" = 1 ] || vm_die "no ssh on 127.0.0.1:2328: was Tiger installed and configured per README.md?"
"$here/g.sh" 'uname -s'

if [ -n "$TAR" ]; then
    rm -rf "$W/src"; mkdir -p "$W/src"
    tar xf "$TAR" -C "$W/src"
    src=$W/src
else
    src=$repo
fi
echo "== upload sources"
tar cf - --format=ustar -C "$src" \
    main.c relay.c tui.c mcp.c port.h relay.h tui.h mcp.h acp.h a2a.h \
    cJSON/cJSON.c cJSON/cJSON.h \
    testing/fakeapi.c testing/mcp.sh testing/vmcheck.sh | \
    "$here/g.sh" 'rm -rf w/gork && mkdir -p w/gork && cd w/gork && tar xf -'

echo "== build gork and fakeapi"
"$here/g.sh" 'cd w/gork && cc -O2 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -o gork main.c relay.c tui.c mcp.c cJSON/cJSON.c -lncurses -lm && cc -O2 -o fakeapi testing/fakeapi.c && ls -l gork fakeapi'

echo "== checks (testing/vmcheck.sh)"
"$here/g.sh" 'cd w/gork && sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' | tee "$W/shots/vmcheck.out"
grep -q 'all checks passed' "$W/shots/vmcheck.out" || vm_die "the guest's checks did not all pass"
echo "provision: all Tiger vmcheck.sh checks passed"
