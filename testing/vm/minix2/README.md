# Minix 2.0.4 (i386, ACK) in QEMU

gork on Minix 2.0.4 from the stock i386 installation media (ROOT.MNX,
USR.MNX, USR.TAZ, NET.TAZ and SYS.TAZ from minix1.woodhull.com), on
QEMU's pc machine with an NE2000: installed from scratch, built in the
guest by hand (`minix2.c`, [docs/build/minix.md](../../../docs/build/minix.md))
and checked with `testing/vmcheck.sh`.

```
testing/vm/minix2/fetch.sh           # the 2.0.4 media, once
testing/vm/minix2/provision.sh       # install, sets, network, gork, checks
```

`provision.sh` runs the rest by itself; to work step by step:

```
testing/vm/minix2/up.sh i            # boot the installation floppy
testing/vm/minix2/install.py         # partition, setup, finish, halt
testing/vm/minix2/up.sh              # boot the installed disk, log in root
```

`$GORK_VM/minix2` (default `~/.cache/gork-vm/minix2`) holds `dl/` (the
media, each sha256 pinned, and padded `.pad` copies of the TAZ sets),
`boot144.img` (ROOT.MNX padded to 1.44 MB), `disk.img` (the 100 MB raw
disk), `vga.bin` (the last screen dump), `mon.sock` (QEMU monitor),
`tools/telnet.py`, `shots/` and `xfer/` (served to the guest at
10.0.2.2:8000).

- `fetch.sh` downloads the i386 sets (ROOT.MNX, USR.MNX, USR.TAZ,
  NET.TAZ) and SYS.TAZ from `minix1.woodhull.com/current/2.0.4` and
  makes `boot144.img` by zero-padding ROOT.MNX: QEMU's floppy driver
  loses the last block of every cylinder, so only the boot monitor is
  ever read from a floppy.  (The davidgiven QD 64 MB image is the i86
  16-bit build: its programs are capped at 64 KB, its ACK passes cannot
  compile main.c, and the kernel cannot run i386 binaries.)
- `up.sh` starts QEMU (pc, 32 MB, 486, `disk.img` on IDE 0, `ne2k_isa`
  at 0x300 IRQ 9 on QEMU's user network, host port 2323 forwarded to
  the guest's 7, monitor on `$W/mon.sock`).  Minix 2 has no serial
  console: the console is the VGA text screen.  `lib/vmcon.py` reads it
  with the monitor's `pmemsave` of 0xB8000 at the CRTC start address
  (Minix scrolls by moving the start address, not by copying the
  buffer; the registers are read through the monitor's `i`/`o`) and
  types with `sendkey`; `lib/vga.py` prints the screen, `minix2/console.py
  'command'` runs one command on the root shell and prints the result.
  `up.sh i` stops at the boot monitor; `up.sh` waits for the monitor
  menu, presses `=`, waits for `login:` and types `root` (no password).
  `HDB=`, `HDC=`, `HDD=` attach TAZ sets as IDE 1..3, padded up to a
  whole 16-head 63-sector cylinder (516096 bytes): Minix's at_wini
  sizes a disk from the CHS geometry QEMU reports and loses the rest.
- `install.py` drives the RAM-disk installer on the VGA console.  It
  starts the boot monitor with `ramimagedev = c0d1` (ROOT.MNX as a disk)
  and answers `/usr` with `c0d2` (USR.MNX).  `partition -m /dev/c0d0
  81:0+*`, then `/dev/fd1` is remade as block 3,5 (c0d1) so Minix's
  `setup` reads the root image from disk; setup runs its note 5 and
  keyboard prompts, quits `part` with `q`, and fails as it always does
  from a RAM disk (`mount /dev/ram /root: Resource busy`).  The script
  then finishes by hand: `mount /dev/c0d1 /root && cpdir /root /mnt &&
  cpdir -f /dev /mnt/dev`, `/etc/fstab` (root `/dev/c0d0p0s0`, usr
  `/dev/c0d0p0s2`), `installboot -d ... /usr/mdec/bootblock /boot`,
  `installboot -m /dev/c0d0 /usr/mdec/masterboot` (setup's `-m
  /dev/c0d0p0` puts masterboot in sector 1, not the MBR), `edparams`
  with `rootdev=c0d0p0s0; ramimagedev=c0d0p0s0; ramsize=1024;
  DPETH0=300:9:0; servers=inet`, `sync` and `halt`.
- `provision.sh` unpacks the USR, NET and SYS sets on the VGA console
  with `uncompress < /dev/c0dN | tar xfp -` (USR and SYS in `/usr`, NET
  in `/`), writes `/etc/inet.conf` (`eth0 DP8390 0 { default; };`) and
  `/usr/local/etc/rc` (`/usr/bin/tcpd echo /bin/sh &`), then boots cold.
  `servers=inet` starts `inet`; `/usr/etc/rc` brings up `dhcpd` (guest
  10.0.2.15) and the standard daemons; the local rc then starts the
  tcpd raw shell on port 7 (echo service) for `telnet.py`, which has no
  login, pty or resolver.  `telnet.py` ends commands with LF only: the
  raw shell keeps a CR, which turned the last word (often a file name)
  into `word\r`.
- Sources go in over HTTP (`urlget http://10.0.2.2:8000/g.tar.Z`):
  `tar --format=ustar` of the gork sources, `compress -b 13` (Minix's
  uncompress only reads 13-bit codes; slirp into its small TCP window
  is about 1 KB/s).  gork is built with the recipe in the build notes
  (`chmem =8000000` on the ACK passes, `=4000000` on gork), as is
  `testing/fakeapi.c`, which on Minix 2 listens on `/dev/tcp` with the
  TCP server's ioctls (`NWIOSTCPCONF`, `NWIOTCPLISTEN`) like `tcpd`
  does.  `testing/vmcheck.sh` runs in the guest and all its checks pass
  (2026-12-21, bookworm QEMU image): its `awk` has no `-v`, so the
  string is written into the awk program.
- Notes: Minix 2 file names stop at 14 characters; there is no select,
  so ACP is not built (`GORK_NO_ACP` in `port.h`) and Esc does not
  stop a reply under way.  `minix2.c` supplies curses' `timeout()` for
  the TUI.  The build is slow in TCG, a few minutes.

To stop: `podman rm -f gork-vm-minix2` (or kill the pid in `$W/qemu.pid`
when QEMU runs on the host).
