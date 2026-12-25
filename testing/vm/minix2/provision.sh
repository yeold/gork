#!/bin/sh
# Minix 2.0.4 (i386): install, unpack the sets, configure the network,
# build gork with the ACK compiler (docs/build/minix.md) and run the
# checks (testing/vmcheck.sh).
#
#   testing/vm/minix2/fetch.sh          once (the 2.0.4 media)
#   testing/vm/minix2/provision.sh      everything below
#
#   up.sh i; install.py    up.sh i boots the installation floppy with
#                          ROOT.MNX and USR.MNX as disks; install.py
#                          partitions, runs setup, finishes by hand what
#                          setup's /dev/ram mount bug leaves undone.
#   up.sh                  boots the installed disk and logs in as root.
#   console.py 'cmd'           types on the VGA console (no serial getty:
#                          lib/vmcon.py reads the screen from VGA memory
#                          at the CRTC start address and types with
#                          sendkey).
#   telnet.py              once the network is up: tcpd /bin/sh on the
#                          raw TCP socket (host 2323 -> guest 7).
#
# The USR, NET and SYS sets are not put in through setup /usr (floppies
# lose blocks under QEMU): they are attached as raw IDE disks and
# unpacked with uncompress | tar.  NET.TAZ carries the kernel
# /minix/2.0.4 and the TCP/IP server; the network comes up on the next
# boot from servers=inet and DPETH0=300:9:0 in the saved boot
# parameters and /etc/inet.conf (eth0 DP8390).  /usr/local/etc/rc (run
# by /etc/rc) starts the raw-shell tcpd after the network daemons.
# Sources go in compressed (compress -b 13: the guest's uncompress only
# reads 13-bit codes, and a download over slirp into Minix's small TCP
# window runs at about 1 KB/s) over HTTP from the host's 10.0.2.2:8000.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root minix2)
D=$W/dl
X=$W/xfer
TAR=${1:-${VM_TARBALL:-}}
for f in ROOT.MNX USR.MNX USR.TAZ NET.TAZ SYS.TAZ; do
    [ -f "$D/$f" ] || vm_die "no $D/$f: run $here/fetch.sh first"
done
mkdir -p "$X" "$W/shots" "$W/tools"
cp "$here/telnet.py" "$W/tools/telnet.py"

con() { python3 "$here/console.py" "$1" "${2:-300}"; }

if [ ! -f "$W/gork-built" ]; then
    echo "== install"
    if [ ! -f "$W/disk.img" ]; then
        "$here/up.sh" i
        python3 "$here/install.py"
    fi

    echo "== sets (USR, NET, SYS) on the VGA console"
    HDB=USR.TAZ HDC=NET.TAZ HDD=SYS.TAZ "$here/up.sh"
    con "cd /usr && uncompress < /dev/c0d1 | tar xfp -" 900
    con "cd / && uncompress < /dev/c0d2 | tar xfp -" 900
    con "cd /usr && uncompress < /dev/c0d3 | tar xfp -" 900

    echo "== network and the raw-shell tcpd"
    con "echo 'eth0 DP8390 0 { default; };' > /etc/inet.conf"
    con "mkdir -p /usr/local/etc"
    con "echo '#!/bin/sh' > /usr/local/etc/rc"
    con "echo 'test \"\$1\" = start || exit 0' >> /usr/local/etc/rc"
    con "echo '/usr/bin/tcpd echo /bin/sh &' >> /usr/local/etc/rc"
    con "chmod 755 /usr/local/etc/rc"
    con "edparams /dev/c0d0p0s0 'DPETH0=300:9:0; servers=inet; save'" 120
    con "halt"
fi

echo "== boot (network comes up; tcpd shell on 2323)"
"$here/up.sh"

# G COMMAND [TIMEOUT]: run COMMAND on the guest's shell over TCP
# (telnet.py: raw /bin/sh on port 7 via tcpd; see telnet.py).
G() {
    case $(vm_mode) in
    host) python3 "$here/telnet.py" 127.0.0.1 2323 "$1" "${2:-120}" ;;
    podman) podman exec -i gork-vm-minix2 python3 /vm/tools/telnet.py \
        127.0.0.1 2323 "$1" "${2:-120}" ;;
    esac
}

echo "== shell"
i=0
until G 'echo READY' 10 >/dev/null 2>&1; do
    i=$((i + 1))
    [ "$i" -ge 30 ] && vm_die "Minix 2 did not come up on port 2323"
    sleep 2
done
G 'id; uname -a' 30 | head -2

if [ ! -f "$W/gork-built" ]; then
    echo "== sources"
    if [ -n "$TAR" ]; then
        cp "$TAR" "$X/gork.tar"
    else
        tar -C "$repo" --format=ustar -cf "$X/gork.tar" \
            main.c relay.c relay.h mcp.c mcp.h tui.c tui.h acp.h \
            minix2.c minix2.h port.h \
            cJSON/cJSON.c cJSON/cJSON.h \
            testing/vmcheck.sh testing/fakeapi.c testing/mcp.sh
    fi
    if command -v compress >/dev/null 2>&1; then
        compress -b 13 -c "$X/gork.tar" > "$X/g.tar.Z"
    else
        vm_image
        podman run --rm -v "$X:/x:z" "$VM_IMAGE" \
            compress -b 13 -c /x/gork.tar > "$X/g.tar.Z"
    fi
    vm_httpd_start "$W"
    sleep 1

    G 'rm -rf /usr/w/gork && mkdir -p /usr/w/gork && cd /usr/w && urlget http://10.0.2.2:8000/g.tar.Z > g.tar.Z && uncompress g.tar.Z && cd gork && tar xfp ../g.tar && echo unpacked' 900

    echo "== build (ACK cc; a few minutes)"
    G 'for p in em_cemcom.ansi em_opt i386/cg i386/as em_led; do chmem =8000000 /usr/lib/$p; done; cd /usr/w/gork && for f in main relay tui mcp minix2 cJSON/cJSON; do echo cc $f; cc -D_POSIX_SOURCE -D_MINIX -DGORK_TUI -DGORK_MCP -c $f.c || exit 1; done; cc -o gork main.o relay.o tui.o mcp.o minix2.o cJSON.o -lcurses -lm && chmem =4000000 gork && ls -l gork' 1800

    echo "== fakeapi"
    G 'cd /usr/w/gork && cc -D_POSIX_SOURCE -D_MINIX -o fakeapi testing/fakeapi.c && ls -l fakeapi' 600
    touch "$W/gork-built"
fi

echo "== checks"
G 'cd /usr/w/gork && sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' 900
echo "provision: all vmcheck.sh checks passed"
