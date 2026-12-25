#!/bin/sh
# Put gork into a running QNX Neutrino 6.2.1 VM, install the dev tools
# from the install CD, build gork and run testing/vmcheck.sh.
#
#   testing/vm/qnx6/fetch.sh           media into $GORK_VM/qnx6/dl, once
#   testing/vm/qnx6/up.sh i; install.py   install QNX, uncheck Photon
#   testing/vm/qnx6/up.sh              boot the disk, log in root (text)
#   testing/vm/qnx6/provision.sh       network, tools, gork, checks
#
# The base install has no compiler and no network configuration.  This
# script first writes /etc/rc.d/rc.local (io-net NE2000 on 0x300/IRQ 9,
# ifconfig en0 10.0.2.15, default route 10.0.2.2, inetd) on the VGA text
# console (lib/vmcon.py), syncs and cold-boots; after that it talks to
# the guest over telnet (qnx6/telnet.py, host port 2326 forwarded into
# QEMU's user network; in podman mode the script runs inside the
# container).  The compiler and headers are the qpk packages on the CD
# under rep621: binutil, gcc, gcc-dev_x86, make, os-dev/x86,
# os-devtools/x86 (6.2.0's 2.1.3 then 6.2.1's 2.1.4 over them).  They
# are copied out of the installer CD to /tmp/qpk first, since the CD is
# then swapped for an ISO with the gork sources and the two shell
# scripts.  The x86/ tree of each package must go both to /x86 and
# stripped into /usr (QNX keeps the base system hardlinked in both).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root qnx6)
D=$W/dl
X=$W/xfer
TAR=${1:-${VM_TARBALL:-}}
[ -f "$D/qnx621.iso" ] || vm_die "no $D/qnx621.iso: run $here/fetch.sh first"
mkdir -p "$X" "$W/shots" "$W/tools"
cp "$here/telnet.py" "$W/tools/telnet.py"

T() {
    case $(vm_mode) in
    host) python3 "$here/telnet.py" "$1" "${2:-300}" ;;
    podman) podman exec gork-vm-qnx6 python3 /vm/tools/telnet.py "$1" "${2:-300}" ;;
    esac
}
M() { python3 "$here/../lib/mon.py" "$W" "$@"; }
con() { python3 "$here/console.py" "$1" "${2:-120}"; }

if ! T 'echo up' 20 >/dev/null 2>&1; then
    echo "== boot the installed QNX (text console, root)"
    "$here/up.sh"
fi

if ! T 'test -f /etc/rc.d/rc.local' 30 >/dev/null 2>&1; then
    echo "== network and inetd in /etc/rc.d/rc.local"
    con "echo 'mount -Tio-net -o ioport=0x300,irq=9,mac=525400123456 /lib/dll/devn-ne2000.so' > /etc/rc.d/rc.local"
    con "echo 'ifconfig en0 10.0.2.15 netmask 255.255.255.0 up' >> /etc/rc.d/rc.local"
    con "echo 'route add default 10.0.2.2' >> /etc/rc.d/rc.local"
    con "echo '/usr/sbin/inetd' >> /etc/rc.d/rc.local"
    con "chmod 755 /etc/rc.d/rc.local; sync" 60 >/dev/null
    M quit >/dev/null 2>&1 || true
    sleep 2
    "$here/up.sh"
fi

echo "== telnet"
i=0
until T 'echo READY' 20 >/dev/null 2>&1; do
    i=$((i + 1))
    [ "$i" -ge 60 ] && vm_die "QNX did not come up on telnet port 2326"
    sleep 2
done
T 'uname -a; ifconfig en0' 30 | head -6

echo "== dev-tool packages from the CD to /tmp/qpk"
T 'ls /fs/cd0/rep621 >/dev/null 2>&1 || { mkdir -p /fs/cd0; mount -t cd /dev/cd0 /fs/cd0; }; ls /fs/cd0/rep621 | wc -l' 60
T 'rm -rf /tmp/qpk; mkdir -p /tmp/qpk' 60 >/dev/null
T 'cd /fs/cd0/rep621; cp binutil-2.10.1A-*.qpk binutil-dev_x86-2.10.1A-*.qpk gcc-2.95.3A-*.qpk gcc-dev_x86-2.95.3A-*.qpk /tmp/qpk/' 180 >/dev/null
T 'cd /fs/cd0/rep621; cp make-3.79.1-*.qpk os-dev-2.1.3-*.qpk os-dev_x86-2.1.3-*.qpk /tmp/qpk/' 180 >/dev/null
T 'cd /fs/cd0/rep621; cp os-dev-2.1.4-*.qpk os-dev_x86-2.1.4-*.qpk os-devtools-2.1.3-*.qpk /tmp/qpk/' 180 >/dev/null
T 'cd /fs/cd0/rep621; cp os-devtools_x86-2.1.3-*.qpk os-devtools-2.1.4-*.qpk os-devtools_x86-2.1.4-*.qpk /tmp/qpk/' 180 >/dev/null
T 'ls /tmp/qpk | wc -l' 60

echo "== sources and scripts on an ISO"
rm -rf "$X/gork"
mkdir -p "$X/gork/cJSON" "$X/gork/testing"
if [ -n "$TAR" ]; then
    rm -rf "$X/src"; mkdir -p "$X/src"
    tar xf "$TAR" -C "$X/src"
    cp "$X/src/main.c" "$X/src/relay.c" "$X/src/relay.h" "$X/src/mcp.c" \
       "$X/src/mcp.h" "$X/src/tui.c" "$X/src/tui.h" "$X/src/acp.c" \
       "$X/src/acp.h" "$X/src/port.h" "$X/gork/"
    cp "$X/src/cJSON/cJSON.c" "$X/src/cJSON/cJSON.h" "$X/gork/cJSON/"
    cp "$X/src/testing/vmcheck.sh" "$X/src/testing/fakeapi.c" \
       "$X/src/testing/mcp.sh" "$X/gork/testing/"
else
    cp "$repo/main.c" "$repo/relay.c" "$repo/relay.h" "$repo/mcp.c" \
       "$repo/mcp.h" "$repo/tui.c" "$repo/tui.h" "$repo/acp.c" \
       "$repo/acp.h" "$repo/port.h" "$X/gork/"
    cp "$repo/cJSON/cJSON.c" "$repo/cJSON/cJSON.h" "$X/gork/cJSON/"
    cp "$repo/testing/vmcheck.sh" "$repo/testing/fakeapi.c" \
       "$repo/testing/mcp.sh" "$X/gork/testing/"
fi
cat > "$X/tools.sh" <<'EOF'
cd /tmp/qpk || exit 1
rm -rf /tmp/inst
mkdir -p /tmp/inst
for p in binutil-2.10.1A-qnx.qpk binutil-2.10.1A-x86-qnx.qpk \
 binutil-dev_x86-2.10.1A-qnx.qpk binutil-dev_x86-2.10.1A-x86-qnx.qpk \
 gcc-2.95.3A-qnx.qpk gcc-dev_x86-2.95.3A-qnx.qpk gcc-dev_x86-2.95.3A-x86-qnx.qpk \
 make-3.79.1-qnx.qpk make-3.79.1-x86-qnx.qpk \
 os-dev-2.1.3-qnx.qpk os-dev_x86-2.1.3-qnx.qpk \
 os-dev-2.1.4-qnx.qpk os-dev_x86-2.1.4-qnx.qpk \
 os-devtools-2.1.3-qnx.qpk os-devtools-2.1.3-x86-qnx.qpk os-devtools_x86-2.1.3-qnx.qpk \
 os-devtools-2.1.4-qnx.qpk os-devtools-2.1.4-x86-qnx.qpk os-devtools_x86-2.1.4-qnx.qpk
do
    echo "== $p"
    tar -xzf $p -C /tmp/inst || exit 1
done
cd /tmp/inst || exit 1
for d in qnx/*/*
do
    [ -d "$d" ] || continue
    echo "== $d"
    for s in usr etc lib opt
    do
        [ -d "$d/$s" ] || continue
        cp -R -f "$d/$s/." "/$s/" || exit 1
    done
    [ -d "$d/x86" ] || continue
    for s in usr etc lib opt
    do
        [ -d "$d/x86/$s" ] || continue
        mkdir -p "/x86/$s"
        cp -R -f "$d/x86/$s/." "/x86/$s/" || exit 1
        cp -R -f "$d/x86/$s/." "/$s/" || exit 1
    done
done
for s in /tmp/inst/qnx/gcc/dev_x86-2.95.3A/x86/script/gcc_links-script \
 /tmp/inst/qnx/binutil/dev_x86-2.10.1A/x86/script/binu_links-script
do
    [ -f "$s" ] && sh "$s" install
done
ln -sf /x86/usr/bin/ld /usr/bin/ld
ln -sf /x86/usr/bin/ld /usr/bin/ntox86-ld
ln -sf /x86/usr/bin/ntox86-as /usr/bin/ntox86-as
ln -sf /x86/usr/bin/ntox86-as /usr/bin/as
ln -sf /x86/usr/bin/make /usr/bin/make
ln -sf /x86/usr/bin/ntox86-gcc /usr/bin/ntox86-gcc
echo TOOLS-DONE
ls -l /usr/bin/ntox86-gcc /usr/bin/ntox86-ld /usr/bin/make /usr/include/curses.h
EOF
cat > "$X/build.sh" <<'EOF'
cd /root/w/gork || exit 1
rm -f *.o gork fakeapi
for f in main relay tui mcp acp cJSON/cJSON
do
    echo "== $f"
    ntox86-gcc -O -DGORK_TUI -DGORK_MCP -c $f.c || exit 1
done
ntox86-gcc -o gork main.o relay.o tui.o mcp.o acp.o cJSON.o \
    -lncurses -lsocket -lm || exit 1
ls -l gork
./gork --version
ntox86-gcc -O -o fakeapi testing/fakeapi.c -lsocket || exit 1
ls -l fakeapi
echo BUILD-DONE
EOF
cat > "$X/test.sh" <<'EOF'
cd /root/w/gork || exit 1
chmod +x testing/mcp.sh
sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh
EOF
if command -v genisoimage >/dev/null 2>&1; then
    genisoimage -quiet -J -r -V XFER -o "$W/xfer.iso" "$X"
else
    vm_image
    podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
        genisoimage -quiet -J -r -V XFER -o /vm/xfer.iso /vm/xfer
fi

echo "== swap the CD: sources and scripts"
T 'umount /fs/cd0 2>/dev/null; echo U' 60 >/dev/null
case $(vm_mode) in
podman) cdp=/vm/xfer.iso ;;
*)      cdp=$W/xfer.iso ;;
esac
M eject -f ide1-cd0 >/dev/null 2>&1 || true
M change ide1-cd0 "$cdp" >/dev/null
sleep 2
T 'mount -t cd /dev/cd0 /fs/cd0; ls /fs/cd0' 60

echo "== tools (qpk unpack; a minute)"
T 'sh /fs/cd0/tools.sh' 900 | tail -12

echo "== sources"
T 'rm -rf /root/w; mkdir -p /root/w; cp -R /fs/cd0/gork /root/w/gork; echo COPIED' 180

echo "== build (ntox86-gcc 2.95.3, a few minutes)"
T 'sh /fs/cd0/build.sh' 1200

echo "== checks"
T 'sh /fs/cd0/test.sh' 900
echo "provision: all vmcheck.sh checks passed"
