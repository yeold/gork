# NeXTSTEP 3.3 (Intel) in 86Box

NeXTSTEP 3.3 for Intel in 86Box 6.0 (a Pentium 133 on an i430HX board):
builds gork with NeXT's `cc -posix` (based on gcc 2.7.2.1), `nextstep.c`
and ncurses 4.2, and passes the batch checks (`testing/vmcheck.sh`,
`testing/fakeapi.c`, `testing/mcp.sh`).  The installer is graphical and
floppy-driven and 86Box's mouse under Xvfb produces garbage pointer
motion, so the install is notes here; `provision.sh` is scripted and
verified.

```sh
testing/vm/next33/fetch.sh      # media, 86Box 6.0, ROMs, ncurses, mawk
testing/vm/next33/up.sh i       # blank 1 GB disk, default 86box.cfg
# install NeXTSTEP 3.3 by hand (below) into img/ns33.img
testing/vm/next33/up.sh         # boot the installed disk
testing/vm/next33/provision.sh  # data CD, build, checks
```

`$GORK_VM/next33` (default `~/.cache/gork-vm/next33`) holds:

- `media/`: `nextstep_3.3_intel.iso`, `developer.iso` and the four
  install/driver floppies (`3.3_Boot_Disk.img`, `3.3_Driver_Disk.img`,
  `3.3_Addl_Drivers.img`, `3.3_Beta_Drivers.img`), all sha256-pinned in
  `fetch.sh` (archive.org items `next-nextstep-3.3` and `nextstep3-3dev`),
  and `data.iso`, which `provision.sh` builds.
- `dl/`: 86Box 6.0 AppImage and ROMs v6.0 (GitHub 86Box/86Box), ncurses
  4.2 and mawk 1.3.3-20080909 tarballs, unpacked into `86box/`.
- `img/ns33.img` (1 GB raw disk), `vm/86box.cfg`, `vm/nvr/`,
  `vm/fd0.img` (the floppy image), `shots/`, `xfer/`, `tools/`,
  `ser.out`/`ser.in` (the COM1 file device, below).

## 86Box machine and console

`86box.cfg`: machine `p55t2p4`, Pentium 133, 64 MB RAM, VGA, PS/2
keyboard and mouse, 1 GB SCSI disk at 0:00 on an Adaptec AHA-154xC
(`aha154xc`, the installer knows SCSI only), CD-ROMs at 0:06
(`developer.iso`) and 0:05 (`data.iso`, slice `sd1h` when mounted),
a WD8013EBT on 86Box's SLiRP network (its SMC16 driver passes ARP but no
TCP to the host) and COM1 as an 86Box **File (COM)** character device:
`path = /w/ser.out`, `input_path = /w/ser.in` in `[File (COM) #1]`.
Writing to `/dev/ttya` in the guest lands in `$W/ser.out`.  86Box's
stdio buffer is 4 KB, so `guest-build.sh` pads its output with more than
4 KB of `X` to flush it.

`up.sh` starts Xvfb :1 and 86Box inside the podman container
`gork-vm-next33` and waits for its window; it also adds the CD paths and
the serial section back to `vm/86box.cfg` when 86Box has saved a config
that dropped them, and creates an empty `ser.in` (86Box pops a modal
error dialog and pauses when the File (COM) input file is missing).
There is no serial console; drive the window with `key.sh` (`-t 'text'`
or key names), `shot.sh img.png`, `waitscreen.sh out.png [timeout]
[stable]` (wait for the screen to stop changing), `disk.sh NAME` (floppy
swap through the Media menu) and `cd.sh PATH` (CD swap).  `stop` is
closing the 86Box window (up.sh does it through `close.py`) so NVRAM
and the config are written; never warm-reset from the menu.

The guest's SMC16 interface never gets TCP through 86Box's SLiRP, and
NetInfo hangs on lookups once a network is up or a host name is set: the
network is left down.  Files go in on the data CD (`provision.sh`) and
results come out on COM1 (`ser.out`).

## Installing NeXTSTEP 3.3 (manual, graphical/floppy)

1. `up.sh i` makes a blank 1 GB `img/ns33.img` and copies the default
   `vm/86box.cfg`.  Boot it, put `nextstep_3.3_intel.iso` in the CD drive
   (`cd.sh /w/media/nextstep_3.3_intel.iso`), insert `3.3_Boot_Disk.img`
   with `disk.sh` and wait for its installer to load.
2. Follow the installer, switching floppies with `disk.sh` when asked
   (Boot, Driver and the additional/beta driver disks): choose SCSI and
   the **Adaptec 1542C** controller (the driver comes from the beta
   drivers floppy; the EIDE drivers install works for the CD-ROM too if
   chosen, but the configuration shipped with this recipe is SCSI),
   install onto the whole disk, and use `nextstep_3.3_intel.iso` for the
   OS packages.
3. After the disk boots, unpack the Developer packages from the developer
   CD as root from `/` (`uncompress -c X.tar.Z |
   /NextAdmin/Installer.app/installer_bigtar xpBf -` for DeveloperTools
   and DeveloperLibs, in dependency order).
4. Make the console a text login:
   - `/etc/ttys`: replace the `console` line with
     `console "/usr/etc/getty std.9600" NeXT on secure` (old file as
     `ttys.gui`), and make the `ttyp*` lines `secure` so root may log in
     from pseudo-terminals;
   - root has no password (leave it so).
   The recipe's `xfer/` at the time of this run had the same changes as
   the hand-built setup: in `/usr/Devices/System.config/Instance0.table`
   `"Boot Graphics" = "No"`, `"Kernel Flags" = "-v"`, `"Active Drivers"`
   with SMC16; `/etc/hostconfig`: `HOSTNAME=next33`, `INETADDR=-NO-`,
   `ROUTER=-NO-` (no `rc.local` network lines: the network is not used).
5. `up.sh` (closes the window and reboots) should reach
   `localhost login:`.  Check with `shot.sh`.

The graphical install itself is not scripted and was not re-run for this
recipe; the disk used for verification (`img/ns33.img`) carries that
hand-installed system.

## Provisioning

`provision.sh` (run from any tree; `VM_TARBALL=tar.gz` sends another one)
does:

1. builds `$W/xfer/` with `gsrc.tar` (sources `main.c relay.c tui.c mcp.c
   nextstep.c port.h relay.h tui.h mcp.h acp.h a2a.h serline.h`,
   `cJSON/cJSON.*`, `testing/fakeapi.c`, `testing/mcp.sh`,
   `testing/vmcheck.sh`), `mawk.tgz`, `nc42.tgz` and `guest.sh` (the
   recipe's `guest-build.sh`), and makes a plain ISO from it as
   `$W/media/data.iso` (genisoimage; the second CD, `sd1h`, listed as
   `gork-vm-qemu`'s genisoimage when the host has none).  ISO9660 swaps
   every name to lower case on NeXT (`GUEST.SH` shows as `guest.sh`).
2. boots the installed disk with `up.sh`, waits 110 s and for the screen
   to settle, then types on 86Box's keyboard: `root`, `exec /bin/sh`,
   `mkdir /usr/w /cd1`, `cd /usr/filesystems/CDROM.fs; ./CDROM.util -m
   sd1h /cd1` and `sh /cd1/guest.sh`.  Keys typed while the kernel is
   still registering devices are lost and there is no way to read the
   console prompt in software, so the whole sequence is retried until
   the guest writes `PROVISION-START` on COM1.
3. `guest-build.sh` builds mawk 1.3.3 and ncurses 4.2 into `/usr/local`
   and the `TERM=NeXT` terminfo entry when the guest lacks them, then
   gork and `fakeapi` with `cc -posix -O -DGORK_TUI -DGORK_MCP
   -DGORK_NO_ACP -I/usr/local/include` (`-DGORK_NO_ACP` because there is
   no `acp.c`; `acp.h` is in the tarball because `main.c` includes it),
   runs `sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh`, and
   writes `PROVISION-BEGIN` .. `PROVISION-END` plus 12 KB of padding to
   `/dev/ttya`.  `provision.sh` reads the block from `$W/ser.out` and
   requires `all checks passed`.

The NeXTSTEP console sends nothing ncurses can use for arrow and page
keys, and Esc cannot interrupt a command, so the TUI was exercised on
the console by hand (see the commit `c32eaed`) rather than by
`vmcheck.sh`.

## What was verified when

`fetch.sh` from a fresh work directory was run on 2026-12-28 (the
archive.org images and the 86Box/mawk/ncurses files checked against the
pinned sha256; the shas of the downloaded ISO and floppies match the
local copies).  `provision.sh` was run against a copy of the recorded
disk (`~/.cache/gork-vm/next33/img/ns33.img`, the system installed and
configured per steps 1-5) from a fresh `GORK_VM`: it booted, logged in,
mounted the data CD, built mawk/ncurses/gork and passed all
`testing/vmcheck.sh` checks.  The graphical install itself was not
re-run.
