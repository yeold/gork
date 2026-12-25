# OS/2 Warp 4.52 (CP2 Refresh, 14.089_W4)

IBM's OS/2 Warp 4.52 with the 2002 fixpack refresh: installs from its two
CDs in QEMU, boots to a text-mode `CMD.EXE` (the generic VESA GRADD
driver traps in `GENPMI.DLL` if the desktop starts), builds gork with
EMX 0.9d fix 04 (gcc 2.8.1) and PDCurses 3.4, and passes the fake API,
fake MCP and TUI checks.

## Media

The archive.org item
`ibm-os-2-warp-4.52-14.089-w-4-cp-2-refresh-2002-04-iso.-7z` has both
ISOs in one 7z (603 MB): `mcp2-refresh-boot-en.iso` is `cd1.iso` (the
boot/companion CD) and `mcp2-refresh-install-en.iso` is `cd2.iso` (the
installation CD with `os2image` and `cid`).  Both are needed: cd1 boots
the installer, which copies the files from cd2.  `fetch.sh` pins the
sha256 of the 7z and of both ISOs.

EMX 0.9d fix 04 (`emxrt`, `emxdev1`, `emxdev2`, `gnudev1`, `gnudev2`,
`emxfix04` and `bsddev`) comes from SourceForge project `emx`, PDCurses
3.4 from project `pdcurses`; all checksums are pinned in `fetch.sh`.
`bsddev.zip` is not in [docs/build/os2.md](../../../docs/build/os2.md)'s
list but is needed for `netdb.h`, `sys/socket.h` and `netinet/in.h`.

## Scripts

    testing/vm/os2/fetch.sh        media into $GORK_VM/os2/dl, once
    testing/vm/os2/up.sh i         blank 500 MB disk, boot cd1 (installer)
    testing/vm/os2/install.py      drive the text + GUI installer
    testing/vm/os2/up.sh           boot the installed disk (text CMD prompt)
    testing/vm/os2/provision.sh    EMX, PDCurses, gork, checks
    testing/vm/os2/console.py CMD   run one command on the VGA text console
    testing/vm/os2/gui.py click X Y | key K | type TEXT   (PM wizard)

## QEMU machine and console

`up.sh` starts QEMU (pc, 256 MB, pentium3, `-vga std`): IDE 0
`$W/os2.qcow2` (qcow2, 500 MB), IDE 0 slave `cd1.iso`, IDE 1 master
`cd2.iso`, a 1.44 MB floppy `$W/floppy.img` (mtools image, for the
CONFIG.SYS round trip), a PCnet card on QEMU's user network (MAC
52:54:00:12:34:56; OS/2 sees it as "IBM PCI Ethernet Adapter",
IBMEANDI.OS2), monitor on `$W/mon.sock`.  QEMU must be 10 or 11 (Debian
sid, the [Containerfile](Containerfile), QEMU 11.1.4): the bookworm QEMU
7.2 traps Warp 4.52 in OS2LVM at boot (TRAP 000e), and QEMU 10.0.13
works but is not what was tested for the install; sid's 11.1.4 is.
There is no serial console.  Warp's installer text screens and the
installed CMD prompt are read from the VGA text buffer with
`lib/vmcon.py` (`console.py` retypes a command until its echo shows, as
CMD.EXE drops keys under QEMU), and the graphical wizard is driven with
monitor `screendump`, `sendkey` and PS/2 `mouse_move`/`mouse_button`
(`gui.py`: pointer clamped to 0,0 then moved in 3-unit steps 0.03 s
apart; 0.88 px per unit in x, 0.49 in y; fast bursts are accelerated and
fly to the corner).

## Installing

`up.sh i` makes a blank disk and boots cd1 with cd2 attached.  The
installer goes straight to Welcome (the "Insert CD" prompt only shows if
cd2 is missing).  The text phase is Welcome, "Volumes Too Small" (the
blank disk has no volume yet), the Logical Volume Management tool, quick
format and HPFS:

- LVM: F5 to Physical View, Enter, Change the disk name -> `A`; Tab to
  the Disk Partition window, Enter, Create a new partition -> one Down
  to Primary partition (the default is Logical) -> Create at the
  beginning/end of free space -> name `A` -> size 499.  F5 to Logical
  View, Enter, Create a new volume -> not bootable -> compatibility
  volume -> drive `C:` -> name `os2` -> choose disk `A` -> Use existing
  partition -> partition `[ A ]`.  F3 then two Downs to "Save the
  changes and exit".  The menus do not repaint their highlight under
  QEMU, but the selection still moves: the Highlight-attribute trick
  does not work, so `install.py` walks the defaults (or counts Downs).
- **Ctrl+Alt+Del** at "Press and hold..." (not a QEMU `system_reset`):
  the partition table is still in OS/2's lazy disk cache
  (`DISKCACHE=D,LW`), and a hard reset loses it, leaving the installer
  hanging on the Warp logo on every later boot.
- After the system files copy the installer reboots into the CD again;
  `up.sh` (boot c) starts the disk for phase 2, the graphical System
  Configuration.  `install.py` puts **cd2 in D:** (`change ide0-cd1`)
  first, because the wizard reads its driver lists from the
  installation CD.  The panels in order: System Configuration, Next
  (mouse); Additional Hardware Support, Next; the Country/Region
  Information, Select System Default Printer and Primary Display
  Driver Install dialogs (OK; the default generic VESA GRADD); Feature
  selection, Next (all defaults); the Installing IBM OS/2 Warp Version
  4 panel, Next (Enter goes to Previous here); Information (empty),
  Next; Select the services, uncheck File and Print Sharing and
  Netscape Communicator (confirm the warning), Next, TCP/IP stays
  checked; Configuration, Install, OK.  Next/OK are mouse clicks by
  coordinate: Enter activates the focused control, not always Next.
  The components copy and the configuration updates for a few minutes.
- The first disk boot then traps in GENPMI.DLL c0000005 (generic VESA
  GRADD with PMSHELL).  `install.py` resets, holds Alt+F1 at the boot
  logo for RECOVERY CHOICES, presses F2, waits for CHKDSK and `[C:\]`,
  copies `C:\CONFIG.SYS` to the floppy, rewrites it here (PROTSHELL ->
  `C:\OS2\CMD.EXE /K C:\STARTUP.CMD`, no `SET RUNWORKPLACE`), writes
  `startup.cmd` (EMX paths, `TERM=ansi`, `HOME=C:\HOME`,
  `ifconfig lan0 10.0.2.15`, `route add default 10.0.2.2 -hopcount 1`)
  and reboots into the text-mode CMD prompt with TCP/IP up.  The disk
  boot sometimes spins on the Warp logo (both in the CD installer and
  phase 2); `install.py` resets after 90 s without a text change.

`install.py` automates this whole walk (text LVM, GUI wizard, trap
recovery, CONFIG.SYS rewrite); `install.py gui` resumes from the
graphical phase, `install.py recover` from the trap.

## Provisioning and checks

`provision.sh` builds an ISO with the unpacked EMX tree, PDCurses 3.4,
the gork sources, `gork.cnf`, `mcp.json` and `startup.cmd`, swaps it in
as cd1 (drive D:), copies them to `C:\EMX`, `C:\PDCURSES`, `C:\GORK`,
writes `C:\GORK.CNF` (`relay = 10.0.2.2:8099`, `api_key = x`,
`model = test`) and `C:\HOME\.gork\mcp.json` (fake MCP HTTP), and builds:

    cd c:\pdcurses\os2
    gcc -x c -O2 -I.. -c ..\pdcurses\*.c *.c
    ar rc pdcurses.a *.o
    cd c:\gork
    gcc -O -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -Ic:/pdcurses -o gork.exe \
        main.c relay.c tui.c mcp.c cJSON/cJSON.c \
        c:/pdcurses/os2/pdcurses.a -lsocket

(`-x c` because the CD gives upper-case `.C` names; `-DGORK_NO_ACP`
because acp.c is not built on OS/2, docs/build/os2.md has the same
change.)  The fake API (`fakeos2.py`, port 8099) and fake MCP
(`testing/fakemcp.py --http 10530`) run beside QEMU, reached at
10.0.2.2.  Checks:
- batch `gork.exe go`: all file tools, path escape refused, `run_command`
  (echo hello, ver, exit 3, dir /b), `out.txt` a/b and `sub\in.txt` 1/2;
- MCP over HTTP: `m1` calls `mcp__fake__echo`;
- TUI: trust prompt, header, `/quit`.

Tools in the guest: EMX gcc 2.8.1 in `C:\EMX\BIN`; no `make` (gork and
PDCurses are compiled by hand); `C:\EMX\DLL` on `BEGINLIBPATH`.
`run_command` runs `%COMSPEC%` (CMD.EXE) and can only be timed out.
OS/2 does not set `HOME`; `startup.cmd` sets it to `C:\HOME` so the
default config is `C:\HOME\.gork.conf`.  `C:\GORK`, `C:\T` (test dir),
`C:\GORK.CNF`, `C:\CONFIG.PM` (the original CONFIG.SYS).

To stop: `podman rm -f gork-vm-os2` (or kill `$W/qemu.pid` on the host).

## What was verified when

On 2026-12-23: `install.py` ran from a blank disk to the text-mode CMD
prompt end to end, then `provision.sh` ran on that disk and all checks
passed (batch, MCP, TUI).  The manual walk above reproduced the same
steps first.  The disk with gork built is also kept at
`$W/os2-provisioned.qcow2` (copy it to `$W/os2.qcow2` to skip the
install).
