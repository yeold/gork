#!/bin/sh
# Put gork into the Mac OS X 10.3 Panther VM over ssh: upload the sources,
# build with the system cc (gcc 3.3) and ncurses, build testing/fakeapi.c,
# and run testing/vmcheck.sh.
#
#   testing/vm/panther/fetch.sh      the prebuilt QEMU image
#   testing/vm/panther/up.sh         boot it to the desktop
#   testing/vm/panther/provision.sh  upload, build, checks
#
# The disk is expected to have the prebuilt image's system configured as
# the README says (xinetd ssh enabled, $W/id_panther.pub in root's and
# flappybob's authorized_keys, Xcode Tools 1.5 installed).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-panther-qemu}
export VM_IMAGE
. "$here/../lib/vm.sh"
W=$(vm_root panther)
TAR=${1:-${VM_TARBALL:-}}
[ -f "$W/dl/MacOSPanther.img" ] || vm_die "no $W/dl/MacOSPanther.img: run fetch.sh first"
export PANTHER_USER=flappybob

if ! "$here/g.sh" 'echo READY' 2>/dev/null | grep -q READY; then
    echo "== boot the configured Panther"
    "$here/up.sh"
fi
echo "== waiting for ssh"
ok=0; i=0
while [ "$i" -lt 60 ]; do
    if "$here/g.sh" 'echo READY' 2>/dev/null | grep -q READY; then ok=1; break; fi
    sleep 5; i=$((i + 1))
done
[ "$ok" = 1 ] || vm_die "no ssh on 127.0.0.1:2329: is ssh enabled and the key installed per README.md?"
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
echo "provision: all Panther vmcheck.sh checks passed"
