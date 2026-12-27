# OS/2 Warp 3 Connect (Blue Spine)

IBM's OS/2 Warp Connect 3.0 from the WinWorld "IBM OS2 Warp 3.0 Connect
(Blue Spine)" archive: installs from its boot floppies and Installation
CD in QEMU, boots to a text-mode `CMD.EXE`, builds gork with EMX 0.9d
fix 04 (gcc 2.8.1) and PDCurses 3.4, and passes the fake API, fake MCP
and TUI checks.

Plain Warp 3 has only the dial-up (IAK) stack; Warp Connect carries the
MPTN TCP/IP and IBMCOM networking pieces the recipe uses.

## Media

* **Warp 3 Connect**: WinWorld's `IBM OS2 Warp 3.0 Connect (Blue Spine).7z`
  (438 MB), unpacked by `fetch.sh` to `Installation.iso` (volume id
  `LANCLNT`), `BonusPak.iso`, `Disk0.img` and `Disk1.img` (the two boot
  floppies; not bootable from the CD — Warp 3 boots the floppies and
  installs from the CD).  The sha256 of the 7z and of all four files is
  pinned in `fetch.sh`.
* **PCNTND.OS2/.NIF** (PCnet NDIS driver) from the OS/2 Warp 4.52
  installation CD (`cd2.iso`, `/cid/nifs/macs/`), fetched from archive.org
  by `fetch.sh` (only those two files are kept; the archive and the files
  are sha256-pinned).  Warp 3 Connect's own NE2000 driver (Eagle
  NE2000plus / `DETNE2.SYS`) says "Ethernet board not found" on QEMU's
  `ne2k_isa`, so the VM uses a PCnet card (`-device pcnet`) with this
  driver instead.
* **EMX 0.9d fix 04** (`emxrt`, `emxdev1`, `emxdev2`, `gnudev1`, `gnudev2`,
  `bsddev`, `emxfix04`) from SourceForge project `emx`, and PDCurses 3.4
  from project `pdcurses`, as in [testing/vm/os2](../os2/README.md).
  `bsddev.zip` supplies `netdb.h`, `sys/socket.h`, `netinet/in.h`.

## Scripts

    testing/vm/os2w3/fetch.sh        media into $GORK_VM/os2w3/dl, once
    testing/vm/os2w3/up.sh i         blank 500 MB disk, boot Disk0.img
    testing/vm/os2w3/install.py      text installer, PM installer, recovery
    testing/vm/os2w3/up.sh           boot the installed disk (text CMD prompt)
    testing/vm/os2w3/provision.sh    EMX, PDCurses, gork, checks
    testing/vm/os2w3/console.py CMD  run one command on the VGA text console
    testing/vm/os2w3/gui.py click X Y | key K | type TEXT   (PM panels)

## QEMU machine and console

`up.sh` starts QEMU (pc, 64 MB, pentium, `-vga std`): IDE 0
`$W/os2w3.qcow2` (qcow2, 500 MB), IDE 1 master (index 2, `ide1-cd0`) the
Installation CD, a floppy image (`Disk0.img`/`Disk1.img` while installing,
`$W/xfer.img` afterwards), a PCnet card on QEMU's user network (mac
52:54:00:12:34:56), monitor on `$W/mon.sock`.  The [Containerfile](Containerfile)
is Debian trixie with QEMU 10.0.13, the version the install and the
installed disk were tested under (the bookworm QEMU 7.2 is not used for
OS/2 here).  There is no serial console: the text screens are read from
the VGA text buffer with `lib/vmcon.py` (`console.py` retypes a command
until its echo shows, as CMD.EXE drops keys under QEMU), and the PM
panels are driven with monitor `screendump` and PS/2 mouse moves
(`gui.py`, 0.88 px per x unit and 0.49 per y unit; the pointer is
clamped to 0,0 and moved in 3-unit steps 0.03 s apart; the monitor
socket must be drained during a long move or QEMU stops reading).

## Installing

`up.sh i` makes a blank disk and boots `Disk0.img`.  Warp 3's installer
runs in three phases:

1. **Floppy text phase.** Disk0 asks for "OS/2 Diskette 1" (`Disk1.img`);
   Welcome! -> Enter -> `Advanced Installation` -> `Preparing the Hard
   Disk` (accept the predefined partition, Enter) -> reboot with
   `Disk0.img` -> "OS/2 Diskette 1" again -> Welcome! -> Enter ->
   `Advanced Installation` -> `Installation Drive Selection` (accept
   drive C:) -> `Select the File System` (HPFS, the default) -> the
   floppies copy the system files and check the configuration ->
   "Remove the diskette and press Enter to restart".
2. **PM installer phase** (640x480).  After the reboot the grey panels
   appear: `System Configuration` -> OK (104,447); `Select System
   Default Printer` -> OK (164,386); the `OS/2 Setup and Installation`
   feature list (all defaults checked) -> Install (323,425); `Advanced
   Options` -> OK (124,359); `Networking Support` -> OK (268,345);
   `Product Selection` -> tick **IBM TCP/IP for OS/2 3.0** (142,268) ->
   OK (120,351); the network adapter list stays on **No Adapter** ->
   Install (73,455).  The products are then transferred to the hard
   disk (a few minutes) and the installer reboots by itself.
3. **Fix and recovery.** The installed `CONFIG.SYS` has
   `PROTSHELL=C:\OS2\PMSHELL.EXE`, no working CD-ROM driver and the
   Eagle NE2000 driver, and it fails to start the desktop cleanly.
   `install.py` resets, holds Alt+F1 at the boot logo for `RECOVERY
   CHOICES`, presses `C` for the command line, and copies from a
   floppy: `PCNTND.OS2`/`.NIF` into `C:\IBMCOM\MACS`, `PROTOCOL.INI`
   (PCNTND_NIF bindings) over `C:\IBMCOM\PROTOCOL.INI`, `CONFIG.TXT`
   over `C:\CONFIG.SYS` (keeping `CONFIG.PM`), `STARTUP.TXT` over
   `C:\STARTUP.CMD` (keeping `STARTUP.INS`) and `SETUP.CMD` over
   `C:\MPTN\BIN\SETUP.CMD`; then it reboots with Ctrl+Alt+Del into the
   text-mode `[C:\]` prompt with the MPTS stack up.

The fixed `config.sys` in this directory is the installed one with
`PROTSHELL=C:\OS2\CMD.EXE /K C:\STARTUP.CMD`, `BASEDEV=IBMIDECD.FLT`
added (the ATAPI CD filter driver is what gives the installed system
`D:` for the xfer ISO; without it `CDFS.IFS` never sees a drive) and
the PCNTND device line in place of `DETNE2.SYS`.  `setup.cmd` is the
MPTS `SETUP.CMD`: `ifconfig lan0 10.0.2.15 netmask 255.255.255.0 up`
and `route add default 10.0.2.2 1`.  `startup.cmd` only sets the EMX
paths (`PATH`, `C_INCLUDE_PATH`, `LIBRARY_PATH`, `HOME`).

`install.py` automates the whole sequence.  `install.py recover` runs
just the fix/recovery stage against a disk that has finished the PM
phase; `install.py gui` runs the PM panels and then recovery.

## Provisioning and checks

`provision.sh` builds an ISO with the unpacked EMX tree, PDCurses 3.4
and the gork sources, swaps it into the CD drive (`ide1-cd0`), copies
everything to `C:`, builds PDCurses (`gcc -x c -O2 -I.. -c ..\pdcurses\*.c
*.c`, `ar rc pdcurses.a *.o`; the source names come upper-cased off the
ISO, hence `-x c`) and builds gork with EMX gcc 2.8.1:

    gcc -O -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -Ic:/pdcurses -o gork.exe \
        main.c relay.c tui.c mcp.c cJSON/cJSON.c \
        c:/pdcurses/os2/pdcurses.a -lsocket

`-DGORK_NO_ACP` is needed because no `acp.c` is built on OS/2.  The
checks run `fakeos2.py` (port 8099) and `testing/fakemcp.py --http 10530`
beside QEMU (10.0.2.2 from the guest):

* batch `go`: every tool call, `run_command`, the path-escape refusal,
  `out.txt` and `Sub\in.txt` contents;
* `m1`: MCP over HTTP (`mcp__fake__echo`);
* TUI: delete `C:\HOME\.GORK\trusted`, start `gork.exe`, type `y` then
  Enter at "Trust this directory?", wait for the `gork 1.7` header,
  `/quit`, and expect the `[C:` prompt.

## What was verified when

The full path from `up.sh i` through `install.py` (floppy text installer,
PM panels, fix recovery, text-mode boot), and then `provision.sh` from
that fresh disk, was run in this tree on 2026-12-27 under QEMU 10.0.13
(podman, trixie image); all checks passed.  `install.py recover` and the
repair against the old hand-built disk (adding `BASEDEV=IBMIDECD.FLT`,
which the old config lacked) were also run during that verification.
