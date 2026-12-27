# OPENSTEP 4.2 (Intel) in 86Box

NeXT's OPENSTEP 4.2 Enterprise for Intel, in 86Box 6.0 (a Pentium on an
i430HX board): Builds gork with NeXT's `cc -posix` (cc 744.13, based on
gcc 2.7.2.1), `nextstep.c` and ncurses 4.2, and passes the batch checks
(`testing/vmcheck.sh`, `testing/fakeapi.c`, `testing/mcp.sh`) over the
86Box SLiRP network.  The installer is graphical and 86Box's mouse under
Xvfb produces garbage pointer motion, so the install is notes here (a
keyboard-driven install on the 86Box window); `provision.sh` is scripted
and verified.

```sh
testing/vm/openstep/fetch.sh      # media, 86Box 6.0, ROMs, ncurses, mawk
testing/vm/openstep/up.sh i       # blank 1 GB disk, default 86box.cfg
# install OPENSTEP 4.2 by hand (below) into img/os42.img
testing/vm/openstep/up.sh         # boot the installed disk
testing/vm/openstep/provision.sh  # mawk/ncurses (if missing), gork, checks
```

`$GORK_VM/openstep` (default `~/.cache/gork-vm/openstep`) holds:

- `dl/os42.7z`: WinWorld "OPENSTEP 4.2 Enterprise" (sha256 pinned), unpacked
  into `media/`: `Openstep-4.2-Intel-User.iso` (the install CD),
  `Openstep-4.2-Intel-Developer.iso` (the developer packages, the CD left
  in the drive after install), `4.2_Install_Disk.img`,
  `4.2_Driver_Disk.img`, `4.2_Beta_Drivers_1.img` and
  `4.2_Beta_Drivers_2.img` (all sha256-pinned in `fetch.sh`).
- `dl/ncurses-4.2.tar.gz` (ftp.gnu.org) and
  `dl/mawk-1.3.3-20080909.tgz` (invisible-island.net), sha256-pinned.
- `dl/86Box.AppImage` (GitHub 86Box/86Box v6.0) and `dl/roms.zip` (the
  v6.0 archive of 86Box/roms), unpacked into `86box/squashfs-root/` and
  `86box/roms/roms-6.0/` by `fetch.sh`; `up.sh` builds the shared
  `testing/vm/86box/Containerfile` image (`gork-vm-86box`, Debian stable
  with Xvfb, xdotool, ImageMagick, python3 and the X libraries).
- `img/os42.img` (1 GB raw disk), `vm/86box.cfg` (from this directory's
  `86box.cfg`), `vm/nvr/` (86Box NVRAM, written on a clean exit),
  `vm/fd0.img` (the floppy image), `shots/`, `xfer/`, `tools/`.

## 86Box machine and console

`86box.cfg`: machine `p55t2p4`, Pentium 133, 64 MB RAM, VGA, PS/2 keyboard
and mouse, 1 GB IDE disk on `0:0` (`../img/os42.img`), ATAPI CD-ROM on
`1:0` (Developer ISO inserted; the User ISO is in the media-menu history),
a PCnet-PCI card (`pcnetpci`) on 86Box's SLiRP network with TCP
forwarding 2323 -> 23, and a 1.44 MB floppy drive (`fd0.img` in history).
`up.sh` starts Xvfb :1 and 86Box inside the podman container
`gork-vm-openstep` and waits for its window; on a fresh `vm/nvr` (first
boot) the Award BIOS stops at "CMOS checksum error - Defaults loaded.
Press F1 to continue", so `up.sh` sends F1 until the boot proceeds.

There is no serial console.  Drive the 86Box window with `key.sh`
(`key.sh -t 'text'` or `key.sh Return Down ...`, xdotool), `shot.sh
img.png` (xwd screenshot into `shots/`), and `disk.sh NAME` (ejects and
reinserts the floppy through the Media menu, overwriting `vm/fd0.img`
from `media/NAME`).  `stop.sh` closes 86Box through its window close
event so NVRAM and the config are written.  Never rely on mouse motion:
86Box under Xvfb turns pointer motion into garbage.

The guest's telnet is only reachable inside the container (86Box's SLiRP
forwards port 2323 in the container); run the helpers through podman exec:

    podman exec gork-vm-openstep python3 /w/tools/sh.py 'CMD' [timeout]
    podman exec gork-vm-openstep python3 /w/tools/up.py SRC DST [timeout]

`sh.py` logs in as root (password `gork42`) over telnet and starts
`/bin/sh`; the first login after boot stalls about 45 s on NetInfo
timeouts.  `up.py` copies a file in with uuencode/uudecode (1.2 MB takes
about a minute).  The fake API and MCP server run in the guest.

## Installing OPENSTEP 4.2 (manual, graphical)

1. `up.sh i` creates a blank 1 GB `img/os42.img` and copies the default
   `vm/86box.cfg`.  Boot it, insert `4.2_Install_Disk.img` with
   `disk.sh 4.2_Install_Disk.img`, and reset the machine (86Box's Action
   menu, Hard Reset) so the BIOS boots the install floppy.  The install
   floppy is the only boot device (the CD is not El Torito-bootable).
2. Follow the installer, switching floppies with `disk.sh` when asked:
   the install disk, then `4.2_Driver_Disk.img`, then
   `4.2_Beta_Drivers_1.img` choosing **EIDE and ATAPI Device Controller
   (v4.03)** for the IDE disk and CD-ROM (the stock driver does not see
   the CD on the second IDE channel); install the OS onto the whole IDE
   disk.  Keyboard: Alt is the Command key, but only when 86Box has
   captured the mouse; otherwise 86Box takes Alt+Q and quits.
3. After the file copy the first boot fails fsck on `/dev/sd0a` because
   the CD on the second IDE channel is not probed.  From the single-user
   shell (or a floppy) copy `EIDE.config/Dual_EIDE.table` over
   `Default.table` on the installed disk (the Beta Drivers 1 floppy has
   these under the EIDE driver), so the second IDE channel is probing on
   boot.  The second installer phase then runs: `Configure` (Alt+S,
   Return at "Save Anyway") and `Installer` (Return).
4. In the installed system, before provisioning:
   - install the NeXT Developer packages (`cc` from the Developer ISO;
     the packages can be unpacked as root from `/` with `uncompress -c
     X.tar.Z | /NextAdmin/Installer.app/installer_bigtar xpBf -`);
   - set the console getty to text mode in `/etc/ttys` (replace the
     `loginwindow` console line with
     `console "/usr/etc/getty std.9600" NeXT on secure`; the old file
     is kept as `/etc/ttys.gui`), and make `ttyp*` entries `secure`;
   - set the root and `me` passwords to `gork42` (`niutil`; the `passwd`
     command drops keys on an emulated console);
   - in `Configure.app` (or the System.config tables) select the
     **AMDPCnet32** (pcnetpci) network driver so `Instance0.table` has
     `AMDPCnet32NetworkDriver` and `Default.table` is `AMD_PCI.table`;
   - `/etc/hostconfig`: `HOSTNAME=ostep`, `INETADDR=-NO-`,
     `ROUTER=-NO-`, `IPNETMASK=255.255.255.0`,
     `IPBROADCAST=10.0.2.255` (leave the network down at boot: with it up
     when NetInfo starts, `netinfod` searches for a parent forever, and
     even so each login waits about 45 s on NetInfo timeouts);
   - `/etc/rc.local` (the file just sources `/etc/hostconfig`; append):
     `ifconfig en0 inet 10.0.2.15 netmask 255.255.255.0 broadcast
     10.0.2.255 up` and `route add default 10.0.2.2 1`.
5. `stop.sh` to flush NVRAM, then `up.sh` should boot to
   `ostep login:`.  Check with
   `podman exec gork-vm-openstep python3 /w/sh.py 'echo ok' 300`.

The hand-built disk at the time of this recipe also had the Developer
packages installed and those changes in place before `provision.sh`; the
installer itself (steps 1-4) is not scripted.

## Provisioning

`provision.sh` boots the installed disk with `up.sh`, waits for telnet,
builds a `gsrc.tgz` of `main.c relay.c tui.c mcp.c nextstep.c port.h
relay.h tui.h mcp.h cJSON/cJSON.c cJSON/cJSON.h testing/fakeapi.c
testing/mcp.sh testing/vmcheck.sh`, uploads it and `guest-build.sh` with
`up.py`, and uploads the two source tarballs only if the guest lacks
them.  `guest-build.sh` then:

- builds mawk 1.3.3 with `./configure --prefix=/usr/local`, `make`,
  `make install`, `ln -s mawk /usr/local/bin/awk` (ncurses's scripts need
  a newer awk than the system's);
- builds ncurses 4.2 with
  `PATH=.:/usr/local/bin:$PATH ./configure --prefix=/usr/local
  --without-cxx --without-ada`, `make`, `make install`;
- compiles the `TERM=NeXT` terminfo entry:
  `sed -n 8,10p /etc/termcap > nx.cap; /usr/local/bin/tic nx.cap`;
- builds gork with the hand-compile from
  [docs/build/nextstep.md](../../../docs/build/nextstep.md):

      for f in main relay tui mcp nextstep cJSON/cJSON; do
          cc -posix -O -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP \
              -I/usr/local/include -c $f.c
      done
      cc -posix -o gork main.o relay.o tui.o mcp.o nextstep.o cJSON.o \
          -L/usr/local/lib -lncurses -lm

  (`-DGORK_NO_ACP` because there is no `acp.c`; `acp.h` is in the
  tarball because `main.c` includes it), and
  `cc -posix -O -o fakeapi testing/fakeapi.c`.

Then `provision.sh` runs `testing/vmcheck.sh ./gork ./fakeapi
./testing/mcp.sh` in `/usr/w/gork` with `/usr/local/bin` first in PATH
(so `awk` is mawk): `--version`, a reply, write_file, list_dir,
run_command, refusal outside the working directory, run_command timeout,
the timed-out command is gone, MCP on stdio, write through a symbolic
link, request timeout.  The guest menu arrow/page keys send nothing the
console curses can use (history and scrolling need a terminal over
telnet, and Esc cannot interrupt a command), so the TUI is exercised on
the console by hand, not by `vmcheck.sh`.

## What was verified when

`fetch.sh` (extraction of the 7z into `media/`, the AppImage and ROMs
unpacking, the pinned file hashes) was run from a fresh work directory on
2026-12-27.  `up.sh` from a fresh NVRAM (the F1 path) booted to the login
prompt and `provision.sh` built gork from the current tree and passed all
`vmcheck.sh` checks on that copy.  On a second run with the guest's
`/usr/local` mawk, ncurses and `TERM=NeXT` entry moved aside,
`provision.sh` uploaded both tarballs, built mawk 1.3.3, ncurses 4.2 and
the terminfo entry from scratch (about 20 minutes under 86Box), rebuilt
gork and passed all the checks again.  The graphical install itself
(steps 1-4 above) is not scripted and was not re-run for this recipe;
the disk used for verification carries that hand-installed system with
its guest configuration.
