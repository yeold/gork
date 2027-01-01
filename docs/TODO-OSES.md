# TODO: operating systems still to test

None of these works yet, though some rows say what was tried. What works is in the
[README table](../README.md#tested-systems), and what works only in an
emulator so far in [TODO-REAL.md](TODO-REAL.md). The notes are expectations, from what gork
needs (a C89 compiler, curses, BSD sockets, `fork`/`pipe`/`select`,
`realpath`) and from what broke on the systems that work. Grouped by
expected effort.

Only major versions belong here, and versions that differ in something
gork depends on: when one release of a line works, its point releases
are taken to work too.

## Unix: probably `configure`, `make` and small fixes

| OS | How to run it | What to expect |
|---|---|---|
| AIX on POWER (3.x, 5.x, 7.x) | QEMU's `40p` (PReP) runs 5.1 without a network (its network driver fails); `ppc64` runs AIX 7.2; 3.x wants real RS/6000 hardware. WinWorld has 3.x to 5.1 | AIX 4.3.3 and AIX PS/2 1.3 work (README), 4.3 with no source change. Needs gcc, or `xlc`. |
| HP-UX 11i v3 | A PA-RISC 2.0 or Itanium machine | 10.20 and 11.11 work, cross-compiled (README). |
| IRIX (5.3, 6.5) | No good emulator; MAME's Indy boots but is slow. Real SGI hardware is the practical route | System V curses, MIPSpro `cc` or gcc. Should be close to Solaris. |
| UnixWare, SCO OpenServer | 86Box: UnixWare 2.1's install floppy boots there (QEMU's BIOS will not boot it, and with that fixed its kernel panics). The 2.1.2 Free Edition's installer then asks for a serial number and activation key, which SCO gave out per user | SVR4 and SVR3 curses; old SCO needs `-lsocket`, which `configure` already looks for. |
| Ultrix, A/UX 1.x and 2.x | GXemul's DECstation (MIPS Ultrix 4.x, with a network) or SIMH (VAX Ultrix), Shoebill (A/UX, fragile) | Pre-ANSI bundled compilers, so gcc, as on SunOS 4 (see [docs/build/sunos4.md](build/sunos4.md)). |
| m68k Macintosh, NetBSD/mac68k or A/UX | QEMU's `q800` machine (a Quadra 800) runs NetBSD/mac68k, though only through its Mac OS booter (a Mac ROM and System 7), and newer QEMU is said to boot A/UX 3; Shoebill runs A/UX on an emulated Mac II | Debian on the same `q800` works, and NetBSD 11.0 on m68k works as virt68k (README), so NetBSD/mac68k should too. A/UX is System V with BSD sockets and a pre-ANSI `cc`, so it needs gcc, as SunOS 4 did. The classic Mac OS on the same machines is a port: see below. |
| Mac OS X (old): 10.0 to 10.3, and Mac OS X Server 1.0 (Rhapsody) | `qemu-system-ppc`; 10.0 and Rhapsody boot less reliably in it | 10.3 Panther works in QEMU (README, `testing/vm/panther/`), with gcc 3.3 from Xcode Tools 1.5 and the system ncurses; 10.4 on PowerPC also works. 10.0 to 10.2 and Rhapsody: untested. |
| SVR4 on the 386: AT&T System V, Intel Unix System V, ESIX | x86 in QEMU or 86Box (floppy installs) | Dell Unix SVR4 works (README). ESIX 4.0.3 on archive.org lacks base disk 10; AT&T's 2.1 on WinWorld has no C compiler or TCP/IP. |
| NeXTSTEP 0.x to 2.x | Previous (68k NeXT machines, with a network) | 68k only. Likely close to OPENSTEP 4.2, with an older NeXT cc. |
| QNX 4 | x86 in QEMU: the 4.25 CD (WinWorld) boots there and its installer runs, but its product installer wants a licence number for every product, the OS included, and installs nothing without one | QNX 6.2.1 works (README). QNX 4 is a different system underneath, with Watcom C 10.6 and a TCP/IP toolkit, both on the same CD. |
| Linux with dietlibc | A cross toolchain | No curses port in common use; batch mode only, if at all. |

## Not Unix, but a POSIX layer exists

| OS | Route | What to expect |
|---|---|---|
| AmigaOS, MorphOS, AROS | ixemul or libnix with gcc; UAE, or AROS in QEMU | `fork` is emulated badly or not at all; sockets come from `bsdsocket.library`. |
| z/OS (UNIX System Services) | No emulator route that is both free and licensed: Hercules runs z/OS, but only with IBM's media (ZD&T, a paid licence). IBM Z Xplore gives free shell accounts on a real z/OS; whether a compiler and outbound TCP are allowed there is the first thing to find out. The public-domain MVS 3.8j (TK4-, TK5) has no USS and is a different job. | USS is a certified Unix: `fork`, BSD sockets, `select`, `realpath` and a curses library are there, and the compiler is `xlc`/`c89` or `ibm-clang`. The wall is EBCDIC: character constants in the source become EBCDIC, while the HTTP headers and the JSON on the wire are ASCII, so gork must be built in ASCII mode (`-qascii` with `xlc`, `-fzos-le-char-mode=ascii` with `ibm-clang`) and its files tagged, or every literal compared against the network breaks. Expect curses and the terminal (3270 or an ssh pty, in EBCDIC) to be the next problem; start with batch mode. |
| OpenVMS | SIMH VAX, Alpha emulators, x86 in a VM | DEC C has sockets and curses, but only `vfork`, and paths are not Unix paths. |
| Atari MiNT | Hatari or ARAnyM | A POSIX layer with gcc; probably feasible. |

## A port, not a build

| OS | What it would take |
|---|---|
| Plan 9 | 9front and Fourth Edition work in batch mode and in a TUI (READMEs). 4e's older APE needs `mkstemp` in `plan9.c` and a new note group for the MCP child. |
| UEFI: working on real PCs | gork works on x86-64 and arm64 UEFI, in batch mode and in a TUI on the firmware's text console (README). Real PCs: see [TODO-REAL.md](TODO-REAL.md). |
| Other boot firmware (coreboot payload, Open Firmware Forth) | U-Boot works, through its UEFI, and barebox and GRUB (x86-64 and arm64 UEFI, BIOS PC over PXE, and PowerPC Open Firmware over `ofnet`) as a command on gork's own TCP/IP (README). coreboot: a payload linked against libpayload gets a small libc and a curses, but libpayload has no network stack or card driver at all, and neither does GRUB's `i386-coreboot` platform. Open Firmware on SPARC64 (`sparc64-ieee1275`) or native Forth client: `powerpc-ieee1275` works via GRUB's `ofnet`. |
| Classic Mac OS on m68k: System 6 (6.0.x) and System 7 (7.0 to 7.6; 8.0 and 8.1 likely the same) | Builds (`macbuild.sh`, docs/build/mac.md) and runs on System 7.5.3 in Basilisk II (`testing/mactest.py`, given a Mac ROM): batch mode and a TUI in a console window, MacTCP for the network, as the barebox and GRUB builds are put together. Released since 1.6; not tried on a real Mac. **The TUI is done (2026-12-30)**: `maccurses.c` draws Monaco 9 cells with bold, dim and reverse on the QuickDraw window, keys come from the event queue (`mackeys.h`), and `mactest.py` runs the trust prompt, a reply in the pane and `/quit`. No Unix underneath: no processes, no `fork`, no command line and no curses library. TCP comes from MacTCP, the only stack System 6 has (Open Transport needs 7.5 or later); neither is BSD sockets, though GUSI wraps them as such (GUSI 1 for MacTCP, GUSI 2 needs Open Transport). `run_command` and MCP go, as on DOS. Paths use `:`. System 6 means a 68000 (Mac Plus, SE) with 1 to 4 MB, no colour and 32 KB code segments, so expect the DOS 16-bit limits; System 7 adds 32-bit addressing on a 68020 or better. Test System 7 in QEMU `q800` (7.1 and later) or Basilisk II, both of which can give the guest a network. For System 6 that is the open question: Mini vMac runs it but has no network, and Basilisk II starts at System 7; MAME's Mac II or SE/30 may do it, unchecked. All of them need a Mac ROM image. Find out first whether Retro68 still targets System 6, and whether its libc and GUSI are enough for `relay.c`. |
| KolibriOS | A small x86 system written in assembly (FASM), with its own TCP/IP stack and drivers for the cards QEMU emulates (RTL8139, PCnet, e1000). No Unix underneath: no `fork`, no curses, and programs reach the kernel through system calls. **It works, in batch mode and in a TUI, since 2026-11-09** (`kobuild.sh`, [docs/build/kolibrios.md](build/kolibrios.md), `testing/kostest.py`): a tool_use round trip in QEMU, reading a file off the guest's own disk, in batch mode and in a `console.obj` window (`koscurses.c`, `kosscreen.c` stand in for curses, which KolibriOS does not have). The socket ABI is `int 0x40` function 75, called from `kos.c` with inline asm, because the gcc/newlib SDK's libc has no socket symbols; `kos.c` is the port's C library, since that SDK also lacks `opendir`/`readdir`, `realpath`, `getcwd`, `putenv`, and its `getenv` is a stub. No `select`: `relay.c` polls `recv` with `MSG_DONTWAIT`, which the stack honours (measured). No `run_command`, no MCP. Paths are `/sys/...`, `/hd0/1/...`, `/rd/1`; no symbolic links and no permission bits. Not tried on real hardware. |
| Nugget Linux 68K (Macintosh Plus, SE, Classic; 0.6) | Mainline Linux 7.3.5 on a stock 4 MB compact Mac: a 68000 at 7.83 MHz, no MMU, booting from 800K floppies (`github.com/ActionRetro/nugget-linux`). A real uClibc-ng userland (BusyBox shell), so less glue than KolibriOS: the crosstool-ng toolchain is m68k 68000, soft float, flat bFLT (`-msep-data`), built in their Docker image (`docker/build-toolchain.sh`), and their own tools link the thread-free `sysroot-bb` uClibc (the default one's threads cost a larger per-process block: 55 KB against 5.5). No MMU means no `fork`: batch mode only, `-DGORK_NO_FORK -DGORK_NO_TUI -DGORK_NO_MCP -DGORK_NO_ACP -DGORK_NO_RUN`, which compiles and links `main.c relay.c cJSON` to a 120 KB binary on a Linux host (checked 2026-12-15; `GORK_NO_MCP` is required or `mcp_tui_command` fails the link). File tools and `relay` over plain HTTP to gork-relay work through POSIX calls; big-endian 68k is already covered by the System 7 build; networking is BlueSCSI/DaynaPORT/Asante Ethernet or SLIP. The wall is memory layout: Nugget gives each flat binary one contiguous power-of-two block for data+bss+stack and warns above 32 KB on a fragmented 4 MB, while gork's static `PATH_MAX` (4096) arrays come to ~60 KB, so a `port.h` branch needs a small PATH_MAX as DOS16 has, plus `flthdr -s` stack sizing; `GORK_NO_FORK` also turns on DOS naming (`gork.cnf`, `_gork`, `;` in `allow`), which wants a Unix-style override. **Port landed 2026-12-18**: `nuggetbuild.sh` builds a bFLT `gork` with `GORK_NUGGET` (Unix naming, PATH_MAX 256, 8 KB stack; data+bss+stack 18 KB), `testing/nuggettest.py` checks the flat file, and `docs/build/nugget.md` has Run/Build/Test. Still open: the live MAME `macplus`/Snow run against `testing/fakeapi.c` (needs a Mac Plus ROM) and real hardware. |
| Tru64 UNIX (DEC OSF/1, Digital UNIX) | Sockets in libc, a system curses, Compaq C. **It works, since 2026-12-19** ([docs/build/tru64.md](build/tru64.md)): Tru64 5.1B (Rev 2650) on Alpha in the ES40 emulator 0.96 on Linux (`ES40-Emu/es40`, headless, serial console, slirp NIC). The system's `cc` (Compaq C 6.5-011) builds gork with no source change (`-D'NAN=sqrt(-1.0)'` avoids cJSON's `0.0/0.0`, which Compaq C rejects); `testing/vmcheck.sh` passes in batch mode, MCP on stdio works, and the TUI runs on the serial console with `TERM=vt100` (reply, `write_file` approval). The install is the normal 5.1B CD install, a few hours under emulation. Untested: 5.0 and older, real hardware. |
| Visopsys | Its own C library and process model. Find out first whether user programs get sockets; expect to rewrite transport, command execution and the TUI. |
| ZealOS, Shrine | The TempleOS forks that add a TCP/IP stack (both are meant to run in a VM with an emulated PCnet card), which plain TempleOS lacks by design. Programs are HolyC (ZealC on ZealOS), compiled by the system itself, not C: no libc, no curses, and everything in one address space in ring 0, so even batch mode has the whole machine. None of the source carries over, cJSON included; this is a separate program that speaks gork's protocol, not a build of gork. **A client works, since 2026-12-19** ([docs/build/zealos.md](build/zealos.md), `zealos/GORK.HC`): a HolyC program that POSTs a task to `/v1/messages` (plain HTTP over the system's own TCP stack), prints the reply and runs `read_file`, `write_file` and `list_dir` on the system's own files, with a small JSON reader; no `run_command` and no MCP, as on DOS. Checked in QEMU on the 2026-12-08 BIOS release (q35, AHCI, PCnet) against `testing/fakeapi.c` (`testing/zealostest.py`): DHCP, a tool_use round trip and the text reply. Its ISO is RedSea, not ISO9660, so `testing/redsea.py` patches it (the client into `/Home`, `/Once.ZC` replaced to mount a second RedSea disk at C: and run it); the live CD is T:, the second ATA disk is C: and needs `MountAHCIAuto;`, and the network stack takes one to three minutes to compile when included. Also run against a real model (2026-12-19): `deepseek/deepseek-v4.1-flash-1214` on OpenRouter through `gork-relay` on the host, with `gork_path = "/api/v1/messages"` and `gork_http_host = "openrouter.ai"`. Untested: Shrine, real hardware, a real NIC. |
| Palm OS (3.x to 5.x) | No processes, no console and no curses: a Palm OS application is an event loop drawing forms. TCP comes from NetLib (Palm OS 3 and up), which is close to BSD sockets but not the same, and `select` exists as `NetLibSelect`. Build with prc-tools (gcc for m68k) or CodeWarrior; Palm OS 5 runs m68k code on ARM through PACE. The TUI becomes a form with a field and a scrolling text area; `run_command` and MCP go, as on DOS. Test in POSE (Palm OS 3.x/4.x ROMs, which can pass NetLib calls to the host's sockets) or the Palm OS 5 Simulator. Memory (a few hundred KB of dynamic heap) and the 32 KB code segment limit are the first walls. |
| Windows Mobile / Pocket PC (Windows CE 3 to 6) | Winsock is there, so `relay.c` should mostly carry over from the Windows build, but there is no console on Pocket PC (third-party PocketConsole adds one), no current directory, no environment variables, and Unicode-only Win32 calls. Build with eMbedded Visual C++ 3/4 or CeGCC (`mingw32ce`). Test in Microsoft's Device Emulator (ARM) or the Pocket PC 2002/2003 emulators (x86), which run on Windows. Batch mode in PocketConsole first; a real UI would be a dialog with an edit box. |
| CP/M, Atari TOS, RISC OS | Harder still: no process model or no sockets that gork could use as it is. |

## More systems with a TCP/IP stack

gork does HTTP itself, so all it needs from the system is TCP sockets
reachable from C. These have them and are not listed above.

| OS | Notes |
|---|---|
| GhostBSD | A FreeBSD desktop distribution; expected to behave like FreeBSD. |
| Darwin / PureDarwin, iOS (jailbroken), Android (Termux, bionic libc) | Unix underneath; Termux has clang and ncurses packages. |
| SerenityOS, Redox, Managarm, ToaruOS, Sortix | Hobby Unix-likes with a POSIX libc, sockets and an ncurses port; each is a small-libc test. |
| ReactOS | Aims at NT compatibility; a native Windows build should run there. |
| eComStation, ArcaOS | OS/2 descendants; the EMX build of Warp 3 and 4.52 should run, and kLIBC is the newer route. |
| Xenix, 386BSD, BSD/OS, 4.3BSD on VAX (SIMH) | Old Unix with TCP/IP. Expect the `realpath` wall that stopped FreeBSD 1.x on the Net/2-era ones. |
| Coherent, PC/IX, Venix 386, early Xenix (8086, 286, IBM PC 1.0 and 2.0) | No TCP/IP of their own: nothing for gork to connect with. Coherent is open source since 2015, so its media is free. |
| Inferno | Programs are Limbo, not C, on its own virtual machine: a rewrite, not a port. |
| Domain/OS, DG/UX, Dynix/ptx, NEWS-OS, UNICOS, Sinix | Vendor Unix; media and emulators are the obstacle, not the code. |
| VxWorks, RTEMS, LynxOS, eCos, NuttX, Zephyr | Real-time systems with BSD-style sockets and a C toolchain, but no `fork` and usually no curses: batch mode at most. |
| IBM i PASE, Stratus VOS, HP NonStop OSS | Mainframe and midrange POSIX environments. (z/OS has its own row above.) |
| GEOS | Has TCP/IP and some sockets layer, but no process model gork can use as it is. |
| MenuetOS, Genode, Fuchsia, seL4-based systems | Networked, but their own APIs: a rewrite of transport and TUI. |

## Suggested order

1. The other boot firmware: **done for GRUB on BIOS (`i386-pc` over PXE)
   and PowerPC Open Firmware (`powerpc-ieee1275` over `ofnet`)**, beside
   barebox and GRUB on UEFI (README). coreboot (`libpayload` and GRUB's
   `i386-coreboot`) has no network driver and is set aside.
2. Classic Mac OS: System 7 runs in Basilisk II (docs/build/mac.md);
   System 6 if an emulator with a network for it turns up.
3. Tru64 on Alpha, in es40: **done (2026-12-19)** — 5.1B installs in the
   ES40 emulator over its serial console; the system's Compaq C 6.5 and
   curses build gork with no source change, and batch mode, MCP on stdio
   and the TUI work ([docs/build/tru64.md](build/tru64.md)). Real
   hardware is untested.
4. ZealOS or Shrine: **done for ZealOS (2026-12-19)** — `zealos/GORK.HC`, a
   HolyC client rather than a port, with `testing/zealostest.py` and
   [docs/build/zealos.md](build/zealos.md). What stopped a first attempt was
   getting the client's source into the guest and answering the boot
   questions; `testing/redsea.py` patches the live CD's RedSea image, and a
   replaced `/Once.ZC` mounts a second RedSea disk at C: and calls the
   client, so no keys are needed. Shrine itself is untested.
5. KolibriOS: **done, batch mode and TUI (2026-11-09), and in Jenkins
   (2026-11-10)** — `kobuild.sh` builds it, `testing/kostest.py` runs a
   tool_use round trip, the TUI and the resolver in QEMU. What is left is
   a run on real hardware; see the row above.
6. The TUI where there is no curses: **done (2026-12-30)** for Plan 9
   (`p9curses.c`: ANSI escapes on `/dev/cons`, driven by
   `testing/vm/9front/tuitest.py` and, from 2026-12-31, the Fourth
   Edition's `testing/vm/plan9-4e/tuitest.py`), UEFI (`eficurses.c`: `ConOut`/`ConIn`,
   run by `testing/uefitest.py` under OVMF and AAVMF) and the classic Mac
   OS (`maccurses.c`: QuickDraw cells on the console window, run by
   `testing/mactest.py` in Basilisk II). The UEFI `-nonet` serial package
   stays batch only.

Set aside for now: AIX on POWER (AIX 5.1 in QEMU has no working network;
AIX 7.2 media is IBM's licensed software), ArcaOS (a current commercial
product), IRIX (hardware or a slow MAME), UnixWare (a licence key for
the Free Edition), QNX 4 (a licence number for each product).
