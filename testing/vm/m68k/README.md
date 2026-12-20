# Debian m68k (q800) in QEMU

gork on Debian sid's m68k port (kernel 6.12.25), in QEMU's Quadra 800
machine (no Mac ROM: the tarball brings `-kernel` and `-initrd`).  Native
build with gcc 16.2: TUI, MCP, ACP; `testing/looptest.py` passes all of
its checks on the emulated 68040.

```
testing/vm/m68k/fetch.sh              # the ready VM (cdimage.debian.org), once
GORK_VM=~/.cache/gork-vm testing/vm/m68k/up.sh          # boot
GORK_VM=~/.cache/gork-vm testing/vm/m68k/provision.sh   # autologin, deps, build, checks
```

`$GORK_VM/m68k` (default `~/.cache/gork-vm/m68k`) holds the download,
`debian-m68k/` (the unpacked tarball: qcow2 + swap + vmlinux + initrd),
`ser.log`/`ser.in` (serial console), `mon.sock`, `xfer/`.

- `fetch.sh` downloads Debian's `debian-m68k.tar.gz`
  (<https://cdimage.debian.org/cdimage/ports/vm/debian-m68k.tar.gz>, the
  2025-04-30 image) with its sha256 checked, and unpacks it.
- `up.sh` boots it: `-M q800 -m 1000 -audiodev none,id=snd0`, the discardable
  `debian_m68k-swap.qcow2`, a `dp83932` (SONIC) NIC on QEMU's user network
  (guest 10.0.2.15, host 10.0.2.2), `-kernel vmlinux-6.12.25-m68k -initrd
  initrd.img-6.12.25-m68k -append "root=/dev/sda2 rw console=ttyS0"`, and
  the serial console on `$W/ser.sock` (`../lib/ser.py`).  KARGS adds kernel
  arguments; `KARGS=init=/bin/bash` is the rescue boot provision.sh uses.
- The tarball's VM has no root login on ttyS0 and password checking
  (yescrypt) takes over a minute on the emulated 68040, so provision.sh
  does a rescue boot once, writes
  `/etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf`
  (`agetty --autologin root ... ttyS0`), enables `serial-getty@ttyS0` and
  boots normally: the serial console is then a root bash (driven through
  the FIFO by `../lib/sh.py`).
- Network comes up by DHCP from the VM's own configuration.  `gcc`,
  `make` and `python3` were already in the image; `libncurses-dev`,
  `wget`, `autoconf` and `automake` come from apt (Debian's sid archive
  over the user network).
  `linux-image-*` is pulled in as a dependency and its postinst fails on
  the q800; the kernel is the one QEMU loads, so provision.sh removes those
  packages (`dpkg --remove`) after the install.
- The tree is tarred from the working copy (no `gork` binary, no `*.o`,
  no generated autotools files), served on the host's 127.0.0.1:8000
  (guest 10.0.2.2:8000) and fetched with `wget`.  The generated files are
  not in the repository, so `autoreconf -i` first.  Then `./configure
  --enable-tui --enable-mcp --enable-acp && make -j2` (about 3 minutes),
  `cc -O -o fakeapi testing/fakeapi.c`, `sh testing/vmcheck.sh ./gork
  ./fakeapi ./testing/mcp.sh` and, python3 being there, `python3
  testing/looptest.py ./gork` (TUI checks included, in the pseudo-terminal
  the suite makes).

Checked from a fresh work directory (podman QEMU, TCG): 2026-12-19 the
rescue boot, autologin boot, DHCP, apt, build (gork 457924 bytes,
TUI+MCP+ACP), vmcheck.sh and looptest.py all passed; 2026-12-20 again
end to end with the `autoreconf -i` path (autoconf/automake from apt, no
generated files in the tarball), vmcheck.sh and looptest.py all passed.

To stop: `podman rm -f gork-vm-m68k` (or kill `$W/qemu.pid` on a host with
QEMU).
