# SunOS 4.1.4 (Solaris 1.1.2) on QEMU SPARCstation 5

gork on SunOS 4.1.4 for SPARC, in QEMU's `SS-5` machine with the real
SS-5 PROM (`ss5.bin`), serial console on ttya.  Sun's `cc` is pre-ANSI and
its make, awk and curses are too old, so the tools are built in the guest
first: gcc 2.95.3, GNU make 3.79.1, mawk 1.3.3 and ncurses 5.9 into
`/usr/local` (a symlink to `/home/local`, on the big `/home` partition).
Then gork, by hand, with `sunos4.c` (see [docs/build/sunos4.md](../../../docs/build/sunos4.md)),
and `testing/vmcheck.sh` passes.

```
testing/vm/sunos4/fetch.sh            # media and tools, once
testing/vm/sunos4/up.sh i             # boot the CD installer
testing/vm/sunos4/install.py          # suninstall over the serial console
testing/vm/sunos4/provision.sh        # boot, tools, gork, checks
```

`$GORK_VM/sunos4` (default `~/.cache/gork-vm/sunos4`) holds `dl/` (the
ISO, `ss5.bin`, and the four tool tarballs, each with its sha256 pinned),
`disk.qcow2` (2 GB), `ser.log`/`ser.in` (serial console), `mon.sock`,
`xfer/` and `x.iso` (the CD that carries the sources into the guest).

- `fetch.sh` downloads the SunOS 4.1.4 SPARC release ISO (archive.org
  `solaris112sparc`), the SS-5 PROM (github `andarazoroflove/sparc`), gcc
  2.95.3, GNU make 3.79.1, mawk 1.3.3 (archive.debian.org; mawk 1.3.4's
  autoconf 2.52 configure cannot run under SunOS's sh) and ncurses 5.9.
- `up.sh` starts the VM: SS-5, 64 MB (`MEM=...` overrides), `ss5.bin`,
  disk on SCSI target 3, CD on target 6 with 512-byte blocks, a `lance`
  NIC on QEMU's user network (guest 10.0.2.15, host 10.0.2.2; telnet on
  host 2324 if inetd runs telnetd).  The PROM resets its NVRAM at every
  start and reads the Sun keyboard until `input-device` is ttya, so
  `mon.py` types `setenv input-device ttya` and `reset` on the keyboard
  (`sendkey`), and the PROM then appears at `ok` on ttya; `expect.py`
  sends `setenv diag-switch? false` and `boot cdrom` or `boot disk`.
  `up.sh i` boots the CD installer; `BOOT="boot -s"` and `CD=...` override
  the boot command and CD; `MARK=...` what it waits for.
  QEMU's SS-5 stalls about half the time right after `dump on sd0b`, the
  CPU spinning in a kernel trap handler (seen with QEMU 7.2, 10.0 and
  11.1, with default and other CPU models, 64 and 128 MB, with and
  without the NIC or CD, raw or qcow2 disk); a fresh start usually boots,
  so `up.sh` retries until it sees `login:` (or `SunOS` for `i`).
- `install.py` drives the installer from the first CD prompt: install
  miniroot on the disk, format and label it (type 13, SUN2.1G), reboot
  the miniroot, `suninstall` custom / vt100 / US Pacific / host `sunos` /
  `le0` 10.0.2.15 / default partitions (`a` 31 MB `/`, `b` 100 MB swap,
  `g` 47 MB `/usr`, `h` 1.9 GB `/home`) / software `all`, then mounts the
  new root and `/usr` from the miniroot and renames `/usr/etc/rpc.lockd`
  to `.off`: `rc.local` starts it every boot, and its
  `Cannot contact status monitor!` flood makes the serial shell unusable.
- The installed system boots to `sunos login:`; root has no password,
  and root's shell is csh, so `provision.sh` starts `/bin/sh` and drives
  it with `../lib/sh.py` (PATH there has no `/usr/local/bin`, so it sets
  one).  `provision.sh` puts the uncompressed source tarballs and a
  `build.sh` on an ISO (`genisoimage -r` in the container), swaps it in
  with `mon.py change cdrom`, and mounts it with
  `/etc/mount -r -t hsfs /dev/sr0 /cdrom`.  `build.sh` builds gcc 2.95.3
  with Sun's cc (moving the indented `#endif` in `gcc/function.c` to
  column 0, and creating empty `cpp.info`/`gcc.info`), GNU make 3.79.1,
  mawk 1.3.3 (with `NO_SPRINTF_IN_STDIO` deleted from `config.h`),
  ncurses 5.9, and gork by hand, then compiles `testing/fakeapi.c` and
  runs `testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh`.  It skips
  the tools already built on a rerun; logs are in `/home/w/*.log` in the
  guest.  The build takes about an hour on the emulated SS-5 (gcc alone
  ~45 minutes).  Checked on 2026-12-20: `install.py` on a fresh disk, gcc
  2.95.3 and GNU make 3.79.1 built from source, then mawk 1.3.3, ncurses
  5.9 and gork (327680 bytes, TUI and MCP) on a rerun, and all
  `vmcheck.sh` checks pass with the bookworm QEMU image.

To stop: `podman rm -f gork-vm-sunos4` (or kill `$W/qemu.pid` on a host
with QEMU).
