#!/bin/sh
# Put gork into the Debian m68k VM, build it natively, and run the checks.
#
#   testing/vm/m68k/fetch.sh          once
#   testing/vm/m68k/provision.sh      everything below
#
# The tarball's VM has no root login on the serial console and password
# checking (yescrypt) takes over a minute on the emulated 68040, so the
# first boot is a rescue one (init=/bin/bash): install a systemd drop-in
# giving root an autologin on ttyS0, then boot normally.  After that the
# serial console is a root bash (lib/sh.py drives it); the build deps
# come from Debian's sid archive over the user network, the source over
# HTTP from the host's xfer/ (10.0.2.2:8000), and the checks are
# testing/vmcheck.sh (and testing/looptest.py when the VM has python3).
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root m68k)
mkdir -p "$W/xfer" "$W/shots"

S() { python3 "$here/../lib/sh.py" "$W/ser.log" "$W/ser.in" "$1" "${2:-300}"; }

if [ ! -f "$W/.autologin" ]; then
    echo "== rescue boot: root autologin on ttyS0"
    KARGS=init=/bin/bash "$here/up.sh"
    S 'mount -t proc proc /proc' 60 || true
    S 'mount -t sysfs sys /sys' 60 || true
    S 'mkdir -p /etc/systemd/system/serial-getty@ttyS0.service.d' 60
    S "printf '[Service]\nExecStart=\nExecStart=-/sbin/agetty --autologin root --keep-baud 115200,38400,9600 ttyS0 \$TERM\n' > /etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf" 60
    S 'ln -sf /lib/systemd/system/serial-getty@.service /etc/systemd/system/getty.target.wants/serial-getty@ttyS0.service' 60
    S 'cat /etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf' 60
    S 'sync' 60
    vm_stop m68k "$W"
    sleep 1
    echo ok > "$W/.autologin"
fi

if ! S 'echo up' 30 >/dev/null 2>&1; then
    echo "== boot"
    "$here/up.sh"
fi

echo "== network"
S 'ip -4 addr show scope global; ip route' 60
if ! S 'ip -4 addr show scope global | grep -q inet' 30; then
    S 'dhclient eth0 || busybox udhcpc -i eth0' 120 || true
    S 'ip -4 addr show scope global' 60
fi

echo "== packages"
S 'command -v gcc make wget python3; python3 --version' 60 || true
S 'apt-get update' 1200
S 'DEBIAN_FRONTEND=noninteractive apt-get install -y gcc make libncurses-dev wget autoconf automake || true' 3600
# linux-image-* (pulled in as a dependency) fails its postinst on the q800;
# the kernel comes from -kernel, so drop it and check what we need is there.
S 'dpkg --remove linux-image-m68k linux-image-7.3.9+deb14-m68k >/dev/null 2>&1 || true; dpkg --audit; command -v gcc make autoreconf' 300

echo "== source and build"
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
S 'mkdir -p /root/w && cd /root/w && wget -qO- http://10.0.2.2:8000/gsrc.tar | tar x && ls main.c' 300
# the generated autotools files are not in the repository: autoreconf
S 'cd /root/w && autoreconf -i >/tmp/ar.log 2>&1 && ./configure --enable-tui --enable-mcp --enable-acp >/tmp/conf.log 2>&1 && make -j2 >/tmp/make.log 2>&1; tail -3 /tmp/make.log; ls -l gork' 1800

echo "== checks"
S 'cd /root/w && cc -O -o fakeapi testing/fakeapi.c && sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh' 900
if S 'command -v python3' 30; then
    S 'cd /root/w && python3 testing/looptest.py ./gork' 1200 || true
fi
