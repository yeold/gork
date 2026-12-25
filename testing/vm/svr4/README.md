# Dell UNIX System V Release 4.0 Issue 2.2

The 1992 i386 release for Dell's 386/486 machines.  It installs from
1.44 MB floppies in QEMU, builds gork with its own `cc -Xa`, and
passes `testing/vmcheck.sh` (11 checks) over loopback.

## Media

The WinWorld item "DELL Unix System V Release 4.0 Issue 2.2 (1992)
(3.5-1.44mb) (Tape cpio)".  The download page gives a mirror link; the
7z is sha256-pinned in `fetch.sh`, whose 77 floppy images are unpacked
flattened into `$GORK_VM/svr4/dfd` as `boot.img`, `system.img` and
`base0..base30.img` (plus package floppies).  The tape images in the
same archive have every line feed turned into CR LF and do not install;
only the floppies are used.

## Scripts

    testing/vm/svr4/fetch.sh        download and unpack the floppies
    testing/vm/svr4/up.sh i         boot boot.img on a fresh 400 MB disk
    testing/vm/svr4/up.sh n         boot the installed disk, start only
    testing/vm/svr4/install.py      swap system.img, partition, base0..base30,
                                    network form, time zone, reboot, licence,
                                    setup OA&M exit, root
    testing/vm/svr4/up.sh           boot the installed disk, wait Console Login,
                                    log in root (no password)
    testing/vm/svr4/provision.sh    sources on a cpio floppy, build, vmcheck.sh
    testing/vm/svr4/console.py CMD  run one command on the VGA console

## QEMU machine and console

`up.sh` starts QEMU (pc, 16 MB, 486): IDE 0 `$W/disk.img` (raw 400 MB),
floppy A (boot.img; `install.py` and `provision.sh` swap it through the
monitor with `change floppy0`), an NE2000 on the installer's user
network (`iobase=0x300,irq=3`) because the installer's network form
wants a card, monitor on `$W/mon.sock`, `-vga std -display none`.

The console is VGA text only (no serial console), so `lib/vmcon.py`
drives it through the QEMU monitor: `sendkey` for typing and a
`pmemsave` of `0xB8000`, sliced at the VGA CRTC start address (SVR4
scrolls in hardware).  There is no `expect` on a serial port.

## Installation

`install.py` drives the screens:

1. `Insert the SYSTEM diskette` -> `change floppy0 /vm/dfd/system.img`,
   Enter; media `3` (floppy).
2. Accept the recommended whole-disk partitioning and slice layout
   (`y`, `y`).  (The old hand notes went through `fdisk` to keep a
   partition; a blank disk needs none of that.)
3. `Floppy Disk 0 of 30 and strike ENTER.` -> for each of base0..base30,
   `change floppy0 /vm/dfd/baseN.img` and Enter; the installer asks for
   the next disk, about 10 s a floppy.  The count is displayed zero
   based: base30 is "30 of 30".
4. `2) End Installation`; machine information form: name `dell`,
   IP `10.0.2.15`, domain and nameserver left empty,
   mask `255.255.255.0`, gateway name `gateway`, IP `10.0.2.2`
   (fields are cleared with Space, advanced with Enter).
5. Time zone `MET-1DST` (`y`); press a key to reboot; accept the
   licence (`y`); at `Console Login:` log in as `setup` (no password),
   press Enter at `Press <ENTER> to start OA&M`, then F7 and RIGHT
   RIGHT ENTER to pick `exit` in the command menu.  This is the
   installer's first-time setup; skipping it leaves the licence
   acceptance unrecorded (the next boot asks again).  At
   `Console Login:` again type `root` (no password).  `install.py`
   runs `sync` and quits QEMU so the next boot is a cold start.

## The warm-reboot power quirk

Any warm reboot of the guest (the installer's reboot, `shutdown -i6`)
makes Dell's kernel power monitor believe the battery is at 1% and
power off the machine 30 seconds after login (`Emergency shutdown
initiated`), even though the disk is fine.  Only a fresh QEMU process
clears it: once the machine is shut down, start `up.sh` (cold start) and
it stays up.  That is why `install.py` stops QEMU at the end and
`provision.sh` expects a fresh `up.sh` boot; do not reuse a QEMU that
warm-rebooted.

## Provisioning and quirks

`provision.sh` puts the sources, `testing/` and two shell scripts
(`build.sh`, `test.sh`) in one cpio archive on a 1.44 MB floppy (GNU
cpio `-H odc`, which SVR4 `cpio` reads; padded to the floppy size),
swaps it into floppy0 and unpacks it into `/home/gork/src` with
`cpio -icdv < /dev/rfd0135ds18`.  It then builds with the commands in
`docs/build/svr4.md` (now with `acp.c`), builds
`testing/fakeapi.c -lsocket -lnsl`, brings up `ifconfig lo0
127.0.0.1 up`, and runs `testing/vmcheck.sh` entirely inside the guest.
The guest needs no network card for this: QEMU emulates no WD80x3, and
Dell's Ethernet driver is `wdn` (or Intel 82586).  For real network
tests, `docs/build/svr4.md` describes 86Box with a WD8013.

Things this old system does that scripts must avoid:

- The console tty line discipline cuts long command lines: keep each
  `console.py` command short and put multi-line work in a `sh` script.
  Do not `exit` or the root login shell logs out; run scripts as
  `sh build.sh`.
- `/bin/sh` is Bourne and keeps `\"` inside double quotes (so awk
  programs are single-quoted and the search string is passed as a
  `p=STRING` assignment).
- `awk` is the old Aho version: no `exit expr` (use `if (f) exit 0;
  exit 1`), a function call alone is not a pattern (write
  `index($0, p) != 0`), and a record longer than its buffer ("record
  too long", then a memory fault) must be split, so `has()` sets
  `RS="}"` to chop the fake API's JSON log.
- `od` has no `-A`; `ls` output has no group column alignment of GNU;
  `rm -rf` refuses to remove the current directory.
- `cc -Xa` warns about `>=`/`>` cast semantics in a few places and
  cJSON warns about division by zero; both still compile.

Checked on 2026-12-21 with the bookworm QEMU container (QEMU 7.2.22):
fetch, scripted install from blank disk, gork 181216 bytes with Dell
`cc`, fakeapi 14924 bytes, and all 11 `vmcheck.sh` checks pass.
