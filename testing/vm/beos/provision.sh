#!/bin/sh
# Provision a configured BeOS 5 PE Max Edition VM: install Be's Developer
# Tools from the ftp.Be.com CD, build ncurses 5.9, build gork with beos.c
# and run testing/vmcheck.sh.
#
#   testing/vm/beos/fetch.sh          media into $GORK_VM/beos/dl
#   testing/vm/beos/up.sh i           fresh disk.img from dl/maxfix.img
#   testing/vm/beos/install.py        Network prefs (telnet, rtl8139)
#   testing/vm/beos/up.sh             boot the configured disk
#   testing/vm/beos/provision.sh      devtools, ncurses, gork, checks
#
# The BeOS side is reached over telnet (port 2325, baron/gork123) with
# sh.py, which runs each command from a file because the tty takes only
# 256 bytes a line.  Files go in on an ISO swapped into the CD drive
# (mountvolume CDROM -> /CDROM).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root beos)
D=$W/dl
X=$W/xfer
TAR=${1:-${VM_TARBALL:-}}
[ -f "$D/maxfix.img" ] || vm_die "no $D/maxfix.img: run $here/fetch.sh first"
mkdir -p "$X" "$W/tools"
cp "$here/sh.py" "$here/gui.py" "$W/tools/"

case $(vm_mode) in
podman) export VM_IMAGE=${VM_IMAGE:-gork-vm-beos-qemu} ;;
esac

T() {
    case $(vm_mode) in
    host) python3 "$here/sh.py" "$1" "${2:-300}" ;;
    podman) podman exec gork-vm-beos python3 /vm/tools/sh.py "$1" "${2:-300}" ;;
    esac
}

if ! T 'echo up' 20 >/dev/null 2>&1; then
    echo "== boot the configured BeOS"
    "$here/up.sh"
fi

echo "== telnet"
i=0
until T 'echo READY' 20 >/dev/null 2>&1; do
    i=$((i + 1))
    [ "$i" -ge 60 ] && vm_die "BeOS did not come up on telnet port 2325 (run install.py first)"
    sleep 2
done
T 'uname -a' 30 | head -3

echo "== sources and scripts on an ISO"
rm -rf "$X/gork"
mkdir -p "$X/gork/cJSON" "$X/gork/testing"
if [ -n "$TAR" ]; then
    rm -rf "$X/src"; mkdir -p "$X/src"
    tar xf "$TAR" -C "$X/src"
    cp "$X/src/main.c" "$X/src/relay.c" "$X/src/relay.h" "$X/src/mcp.c" \
       "$X/src/mcp.h" "$X/src/tui.c" "$X/src/tui.h" "$X/src/port.h" \
       "$X/src/beos.c" "$X/gork/"
    cp "$X/src/cJSON/cJSON.c" "$X/src/cJSON/cJSON.h" "$X/gork/cJSON/"
    cp "$X/src/testing/vmcheck.sh" "$X/src/testing/fakeapi.c" \
       "$X/src/testing/mcp.sh" "$X/gork/testing/"
else
    cp "$repo/main.c" "$repo/relay.c" "$repo/relay.h" "$repo/mcp.c" \
       "$repo/mcp.h" "$repo/tui.c" "$repo/tui.h" "$repo/port.h" \
       "$repo/beos.c" "$X/gork/"
    cp "$repo/cJSON/cJSON.c" "$repo/cJSON/cJSON.h" "$X/gork/cJSON/"
    cp "$repo/testing/vmcheck.sh" "$repo/testing/fakeapi.c" \
       "$repo/testing/mcp.sh" "$X/gork/testing/"
fi
cp "$D/devtools.zip" "$D/ncurses-5.9.tar.gz" "$X/"

cat > "$X/tools.sh" <<'EOF'
cd /boot || exit 1
mkdir -p /tmp/tools /boot/home/w
unzip -o /CDROM/devtools.zip -d /tmp/tools >/dev/null || exit 1
unzip -o /tmp/tools/DevTools.zip -d /boot >/dev/null || exit 1
export PATH=$PATH:/boot/develop/tools/gnupro/bin:/boot/develop/tools/gnupro/i386-pc-beos/bin
cd /boot/home/w || exit 1
rm -rf ncurses-5.9
tar xzf /CDROM/ncurses-5.9.tar.gz || exit 1
cd ncurses-5.9 || exit 1
echo "== ncurses configure (about 27 minutes)"
./configure --prefix=/boot/home/config --without-cxx --without-cxx-binding \
    --without-ada --without-debug --without-tests > /tmp/nc.configure 2>&1 || \
    { tail -20 /tmp/nc.configure; exit 1; }
for f in include/curses.head include/curses.h; do
    [ -f "$f" ] || continue
    sed 's/typedef char NCURSES_BOOL/typedef unsigned char NCURSES_BOOL/' \
        "$f" > /tmp/curses.tmp && mv /tmp/curses.tmp "$f" || exit 1
done
echo "== ncurses make and install (about 40 minutes)"
make > /tmp/nc.make 2>&1 && make install >> /tmp/nc.make 2>&1 || \
    { tail -20 /tmp/nc.make; exit 1; }
echo TOOLS-DONE
ls -l /boot/home/config/lib/libncurses.a /boot/home/config/include/curses.h
EOF
cat > "$X/build.sh" <<'EOF'
export PATH=$PATH:/boot/develop/tools/gnupro/bin:/boot/develop/tools/gnupro/i386-pc-beos/bin
cd /boot/home/w/gork || exit 1
rm -f *.o gork fakeapi
for f in main relay tui mcp beos cJSON/cJSON
do
    echo "== $f"
    gcc -O -DGORK_TUI -DGORK_MCP -I/boot/home/config/include \
        -I/boot/home/config/include/ncurses -c $f.c || exit 1
done
gcc -o gork *.o -L/boot/home/config/lib -lncurses -lnet || exit 1
ls -l gork
./gork --version
gcc -O -o fakeapi testing/fakeapi.c -lnet || exit 1
ls -l fakeapi
echo BUILD-DONE
EOF
cat > "$X/test.sh" <<'EOF'
export PATH=$PATH:/boot/develop/tools/gnupro/bin
cd /boot/home/w/gork || exit 1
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

echo "== swap the CD: tools, ncurses, gork sources"
T '/boot/beos/bin/mountvolume -unmount CDROM >/dev/null 2>&1; echo U' 60 >/dev/null || true
case $(vm_mode) in
podman) cdp=/vm/xfer.iso ;;
*)      cdp=$W/xfer.iso ;;
esac
python3 "$here/../lib/mon.py" "$W" change ide1-cd0 "$cdp" >/dev/null
sleep 2
T '/boot/beos/bin/mountvolume CDROM >/dev/null || exit 1; ls /CDROM' 60

echo "== devtools and ncurses (about 67 minutes)"
T 'sh /CDROM/tools.sh' 9000 || vm_die "tools.sh failed"

echo "== sources"
T 'rm -rf /boot/home/w/gork; cp -R /CDROM/gork /boot/home/w/gork; echo COPIED' 180

echo "== build gork (Be gcc 2.9)"
T 'sh /CDROM/build.sh' 1200

echo "== checks"
T 'sh /CDROM/test.sh' 900
echo "provision: all vmcheck.sh checks passed"
