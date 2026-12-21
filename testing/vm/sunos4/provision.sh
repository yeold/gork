#!/bin/sh
# Put the SunOS 4.1.4 toolchain into the VM, build gork and run the checks.
#
#   testing/vm/sunos4/fetch.sh           once (media and source tarballs)
#   testing/vm/sunos4/up.sh i            boot the CD installer
#   testing/vm/sunos4/install.py         suninstall, formats and installs
#   testing/vm/sunos4/provision.sh       tools, gork, checks
#
# The installed system has no usable tools for gork's build (Sun's cc is
# pre-ANSI, make and awk too old, curses too old), so the tools are built
# with Sun's cc and the stock tools first: gcc 2.95.3, GNU make 3.79.1,
# mawk 1.3.3 and ncurses 5.9 into /usr/local (a symlink to /home/local, on
# the big /home partition).  Files go in on a hsfs CD (genisoimage -r,
# Rock Ridge), swapped in through the QEMU monitor with mon.py; the guest
# mounts it at /cdrom.  Root's shell on the serial console is csh, so the
# script starts /bin/sh and drives it with lib/sh.py.  Already-built gork
# is reused on later runs.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root sunos4)
D=$W/dl
mkdir -p "$W/xfer" "$W/shots"
for f in gcc-2.95.3.tar.gz make-3.79.1.tar.gz mawk-1.3.3.tar.gz \
         ncurses-5.9.tar.gz ss5.bin sunos414.iso; do
    [ -f "$D/$f" ] || vm_die "no $D/$f: run $here/fetch.sh first"
done

echo "== boot"
"$here/up.sh"

echo "== login (root, then /bin/sh)"
python3 - "$W" "$here" <<'PY'
import os, sys, time
sys.path.insert(0, os.path.join(sys.argv[2], "..", "lib"))
from expect import Expect
W = sys.argv[1]
e = Expect(os.path.join(W, "ser.log"), os.path.join(W, "ser.in"), timeout=300)
e.wait(r"login:", timeout=300, raw=True)
e.send("root\r")
e.wait(r"sunos#", timeout=120, raw=True)
e.send("/bin/sh\r")
e.wait(r"(?s)\n# ?$", timeout=60, raw=True)
print("logged in")
PY

S() { python3 "$here/../lib/sh.py" "$W/ser.log" "$W/ser.in" "$1" "${2:-300}"; }

# the root login shell's PATH has no /usr/local/bin (the built tools)
S 'PATH=/usr/local/bin:/bin:/usr/bin:/usr/ucb:/etc:/usr/etc; export PATH' 30 >/dev/null

# the guest's user network gives 10.0.2.15/8; a default route reaches the host
S 'route add default 10.0.2.2' 30 >/dev/null 2>&1 || true

if S 'test -x /home/w/gork/gork' 30 >/dev/null 2>&1; then
    echo "== gork already built"
else
    echo "== media ISO"
    rm -rf "$W/xfer"
    mkdir -p "$W/xfer"
    gzip -dc "$D/gcc-2.95.3.tar.gz" > "$W/xfer/gcc.tar"
    gzip -dc "$D/make-3.79.1.tar.gz" > "$W/xfer/make.tar"
    gzip -dc "$D/mawk-1.3.3.tar.gz" > "$W/xfer/mawk.tar"
    gzip -dc "$D/ncurses-5.9.tar.gz" > "$W/xfer/ncurses.tar"
    if [ -n "${VM_TARBALL:-}" ]; then
        cp "$VM_TARBALL" "$W/xfer/gsrc.tar"
    else
        tar --format=ustar -C "$repo" -cf "$W/xfer/gsrc.tar" \
            --exclude=.git --exclude=out --exclude='*.o' --exclude='*.a' \
            --exclude=__pycache__ --exclude=./gork \
            --exclude=./configure --exclude=./aclocal.m4 \
            --exclude=./Makefile.in --exclude=./Makefile \
            --exclude=./testing/vm --exclude=./memory-bank .
    fi
    cat > "$W/xfer/build.sh" <<'EOF'
#!/bin/sh
# Runs in the SunOS guest as root (from the hsfs CD) by provision.sh.
PATH=/usr/local/bin:/bin:/usr/bin:/usr/ucb:/usr/etc; export PATH
mkdir -p /home/local /home/w
rmdir /usr/local 2>/dev/null
[ -h /usr/local ] || ln -s /home/local /usr/local
cd /home/w

echo "== gcc 2.95.3"
if [ ! -x /usr/local/bin/gcc ]; then
    rm -rf gcc-2.95.3
    tar xf /cdrom/gcc.tar
    cd gcc-2.95.3
    sed '6930s/^ *#endif/#endif/' gcc/function.c > function.new
    mv function.new gcc/function.c
    : > gcc/cpp.info
    : > gcc/gcc.info
    CC=cc ./configure --prefix=/usr/local sparc-sun-sunos4.1.4 > /home/w/gcc-conf.log 2>&1
    make LANGUAGES=c > /home/w/gcc-build.log 2>&1
    make install LANGUAGES=c > /home/w/gcc-install.log 2>&1
    cd /home/w
fi
echo "gcc: `gcc -v 2>&1 | tail -1`"

echo "== GNU make 3.79.1"
if [ ! -x /usr/local/bin/make ]; then
    rm -rf make-3.79.1
    tar xf /cdrom/make.tar
    cd make-3.79.1
    CC=gcc ./configure --prefix=/usr/local > /home/w/make-conf.log 2>&1
    make > /home/w/make-build.log 2>&1
    make install > /home/w/make-install.log 2>&1
    cd /home/w
fi
ln -s /usr/local/bin/make /usr/local/bin/gmake 2>/dev/null
echo "make: `gmake -v | head -1`"

echo "== mawk 1.3.3"
mawk_ok=0
echo 1 | mawk '{ print }' >/dev/null 2>&1 && mawk_ok=1
if [ "$mawk_ok" = 0 ]; then
    rm -rf mawk-1.3.3
    tar xf /cdrom/mawk.tar
    cd mawk-1.3.3
    chmod +x configure
    CC=gcc ./configure --prefix=/usr/local > /home/w/mawk-conf.log 2>&1
    # SunOS's sprintf returns char*, not int: old mawk needs this deleted
    sed '/NO_SPRINTF_IN_STDIO/d' config.h > config.h.n 2>/dev/null && mv config.h.n config.h
    gmake > /home/w/mawk-build.log 2>&1
    gmake install > /home/w/mawk-install.log 2>&1
    ln -s mawk /usr/local/bin/awk 2>/dev/null
    cd /home/w
fi
echo "mawk: `mawk -W version 2>&1 | head -1`"

echo "== ncurses 5.9"
if [ ! -f /usr/local/lib/libncurses.a ]; then
    rm -rf ncurses-5.9
    tar xf /cdrom/ncurses.tar
    cd ncurses-5.9
    AWK=mawk CC=gcc ./configure --build=sparc-sun-sunos4.1.4 --prefix=/usr/local \
        --without-cxx --without-cxx-binding --without-ada --without-tests \
        > /home/w/ncurses-conf.log 2>&1
    gmake > /home/w/ncurses-build.log 2>&1
    gmake install > /home/w/ncurses-install.log 2>&1
    cd /home/w
fi
echo "ncurses installed"

echo "== gork"
rm -rf gork
mkdir gork
cd gork
tar xf /cdrom/gsrc.tar
for f in main relay serline tui mcp acp sunos4 cJSON/cJSON; do
    gcc -O -DGORK_TUI -DGORK_MCP -I/usr/local/include \
        -I/usr/local/include/ncurses -c $f.c > /home/w/gork-build.log 2>&1 || exit 1
done
gcc -o gork *.o -L/usr/local/lib -lncurses -lm >> /home/w/gork-build.log 2>&1
ls -l gork
echo "build complete"
EOF
    chmod +x "$W/xfer/build.sh"
    if command -v genisoimage >/dev/null 2>&1; then
        genisoimage -r -o "$W/x.iso" "$W/xfer" >/dev/null 2>&1
    else
        vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            genisoimage -r -o /vm/x.iso /vm/xfer >/dev/null 2>&1
    fi
    case $(vm_mode) in
    podman) cdp=/vm/x.iso ;;
    *)      cdp=$W/x.iso ;;
    esac
    python3 "$here/../lib/mon.py" "$W" change cdrom "$cdp" >/dev/null
    S 'mkdir /cdrom' 30 >/dev/null 2>&1 || true
    S '/etc/mount -r -t hsfs /dev/sr0 /cdrom || true' 30 >/dev/null
    S 'ls /cdrom' 30

    echo "== build (logs in /home/w/*.log; takes about half an hour)"
    S 'sh /cdrom/build.sh > /tmp/build.out 2>&1' 5400 || true
    S 'tail -20 /tmp/build.out' 60 || true
    S 'test -x /home/w/gork/gork' 30 || {
        echo "build failed; last logs:"
        S 'for f in gcc-conf gcc-build gcc-install make-conf mawk-conf mawk-build ncurses-conf ncurses-build gork-build; do if [ -f /home/w/$f.log ]; then echo "--- $f"; tail -5 /home/w/$f.log; fi; done' 60 || true
        exit 1
    }
fi

echo "== checks"
S 'cd /home/w/gork && gcc -O -o fakeapi testing/fakeapi.c' 300
S 'cd /home/w/gork && sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' 1200
