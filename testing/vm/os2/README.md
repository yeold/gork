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
    testing/vm/os2/con.py CMD      run one command on the VGA text console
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
`lib/vmcon.py` (`con.py` retypes a command until its echo shows, as
CMD.EXE drops keys under QEMU), and the graphical wizard is driven with
monitor `screendump`, `sendkey` and PS/2 `mouse_move`/`mouse_button`
(`gui.py`: pointer clamped to 0,0 then moved in 3-unit steps 0.03 s
apart; 0.88 px per unit in x, 0.49 in y; fast bursts are accelerated and
fly to the corner).

## Installing

`up.sh i` makes a blank disk and boots cd1 with cd2 attached.  Press
Enter at "Insert the OS/2 Warp CD-ROM ... press Enter" (the installer is
on cd2, which is attached).  The text phase is Welcome, "Volumes Too
Small" (the blank disk has no volume yet), the Logical Volume Management
tool, quick format and HPFS:

- LVM: F5 to Physical View, Enter on the disk, Change the disk name ->
  `A`; Enter again, Allocate from free space (partition `A`, all 499 MB,
  Primary Available); F5 to Logical View, Enter, Create a new volume ->
  does not need to be bootable -> compatibility volume -> drive `C:` ->
  name `os2` -> Use existing partition -> `[ A ]`; F3, Save the changes
  and exit, Ctrl+Alt+Del (or `system_reset`).
- After the system files copy the installer reboots; `-boot d` boots cd1
  again, so `up.sh` (boot c) starts the disk for phase 2, the graphical
  System Configuration: Next (mouse), Additional Hardware Support (Enter
  = Next), Primary Display Driver Install (OK, the default generic VESA
  GRADD), Feature selection (Next, all defaults), the Installing info
  screen (Next), Information (empty, Next), Select the services
  (uncheck File and Print Sharing and Netscape, confirm, Next - a mouse
  click; TCP/IP stays checked), Configuration (Install, OK).  The
  components copy and the configuration updates for a few minutes.
- The first disk boot then traps in GENPMI.DLL c0000005 (generic VESA
  GRADD with PMSHELL).  `install.py` resets, holds Alt+F1 at the boot
  logo for RECOVERY CHOICES, presses F2, waits for CHKDSK and `[C:\]`,
  copies `C:\CONFIG.SYS` to the floppy, rewrites it here (PROTSHELL ->
  `C:\OS2\CMD.EXE /K C:\STARTUP.CMD`, no `SET RUNWORKPLACE`), writes
  `startup.cmd` (EMX paths, `TERM=ansi`, `HOME=C:\HOME`,
  `ifconfig lan0 10.0.2.15`, `route add default 10.0.2.2 -hopcount 1`)
  and reboots into the text-mode CMD prompt with TCP/IP up.

`install.py` automates this whole walk; see the note at the end for how
far its fresh-disk run is verified.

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

On 2026-12-23: the install walk above (text LVM, GUI wizard, GRADD
recovery, CONFIG.SYS rewrite), the network (`ping 10.0.2.2`), the
provisioning by hand and then `provision.sh` end to end pass on the
installed disk (batch, MCP, TUI checks).  `install.py` was written from
that walk; its fresh-disk run got through the Welcome pages into the LVM
tool but is not finished/verified yet (volume creation navigation), so
for now follow the LVM step above by hand if the script stops there.
The installed disk used for the provisioning run is kept at
`$W/os2-provisioned.qcow2` (copy it to `$W/os2.qcow2`).
