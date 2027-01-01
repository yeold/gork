# TODO: test machines anyone can rebuild

Every system in the README table that was tried in an emulator ran in a
VM set up by hand on one machine. The scripts that drive those VMs exist,
but outside this repository and tied to that machine: fixed paths, a
private podman store, and container images built there without a
`Containerfile` kept. [testing/oldvm.sh](../testing/oldvm.sh) (Debian 1.3)
can be rebuilt, and so can 9front (`testing/vm/9front/`) and Plan 9 Fourth Edition (`testing/vm/plan9-4e/`), Debian m68k
(`testing/vm/m68k/`), NetBSD 11.0 virt68k
(`testing/vm/netbsd-virt68k/`), SunOS 4.1.4 (`testing/vm/sunos4/`),
QNX 6.2.1 (`testing/vm/qnx6/`), Dell Unix SVR4 (`testing/vm/svr4/`),
AIX 4.3.3 (`testing/vm/aix43/`), HP-UX 10.20 (`testing/vm/hpux10/`),
HP-UX 11.11 (`testing/vm/hpux11/`), Minix 2.0.4
(`testing/vm/minix2/`), OS/2 Warp 4.52 (`testing/vm/os2/`), OS/2 Warp 3
Connect (`testing/vm/os2w3/`), OPENSTEP 4.2
(`testing/vm/openstep/`), BeOS R5
(`testing/vm/beos/`), NeXTSTEP 3.3 (`testing/vm/next33/`), AIX PS/2 1.3
(`testing/vm/aixps2/`), Mac OS X 10.4 (`testing/vm/tiger/`), 10.3
(`testing/vm/panther/`) and
DOS/Windows 1.x–XP (`testing/vm/doswin/`): each has
fetch.sh, up.sh, provision.sh and a README (the NetBSD one also
install.py, which drives sysinst; the SunOS 4, SVR4, HP-UX, Minix, QNX,
OS/2 4.52 and OS/2 Warp 3 ones drive their installers too; OPENSTEP's
installer is graphical and 86Box's mouse is unusable under Xvfb, so its
install is step-by-step notes; BeOS
R5's install.py drives its Network prefs through the graphical desktop).
The aim: one directory per VM, under `testing/vm/<os>/`, so that someone
else can set up the same environment on their own machine and run the
same checks, with the generic helpers in `testing/vm/lib/`: `vm.sh`
(fetch with sha256, host QEMU or podman with `Containerfile.qemu`,
detach, HTTP server for the guest), `ser.py` (serial socket to a log and
an input FIFO), `rc.py` (run one rc line on a Plan 9 serial console and
print its output), `sh.py` (the same for an sh/bash serial console),
`screen.py` (what a VT100 shows for a stream of escape sequences) and
`expect.py` (wait for text on that screen, then type: curses installers).

## What each VM directory needs

- `fetch.sh`: downloads the media from where it was found (archive.org,
  WinWorld, the vendor) and checks its checksum. The media itself stays out
  of the repository: most of it is someone else's software.
- A `Containerfile` for the emulator, shared where VMs use the same one:
  QEMU from Debian (x86, PowerPC, SPARC, PA-RISC, m68k) and 86Box with its
  ROM set (`testing/vm/86box/Containerfile`, used by OPENSTEP).
- `up.sh`: starts the VM with paths relative to its directory, its
  disks, port forwards and serial or monitor sockets.
- The install, as a script where it is driven by keys or floppy swaps, and
  as step-by-step notes in a `README.md` where the installer is graphical.
- `provision.sh`: copies the gork source in, builds it the way the build
  guide in [docs/build/](build/) says, and runs the fake API checks
  ([testing/fakeapi.c](../testing/fakeapi.c), `fakemcp.py`) against it.

The helpers already written (serial loggers, telnet and ssh runners,
uuencode uploaders, screen readers through QEMU's monitor or pyte) are
generic and can be shared from `testing/vm/lib/`.

## The VMs, by how well they script

| VM | Emulator | Install |
|---|---|---|
| 9front | QEMU x86-64 | **Done**: [testing/vm/9front/](../testing/vm/9front/README.md) — ready-made qcow2 from 9front.org (sha256 pinned), serial console, hget over 10.0.2.2, pcc build, vmcheck.sh and the TUI check (tuitest.py, over the serial console) all pass |
| Plan 9 Fourth Edition | QEMU x86 (386) | **Done**: [testing/vm/plan9-4e/](../testing/vm/plan9-4e/README.md) — stock 9p.io CD installed by install.py over the serial line (distribution repacked in Plan 9's mk9660 format for 9660srv), 9fat disk, hget over 10.0.2.2, pcc build, vmcheck.sh and the TUI check (tuitest.py) all pass |
| NetBSD 11.0 virt68k | QEMU m68k `virt` | **Done**: [testing/vm/netbsd-virt68k/](../testing/vm/netbsd-virt68k/README.md) — sysinst driven by install.py over the serial line, sets over HTTP from the host, hand build (no autoconf in the sets), vmcheck.sh passes |
| Debian m68k | QEMU `q800` | **Done**: [testing/vm/m68k/](../testing/vm/m68k/README.md) — ready VM from cdimage.debian.org (sha256 pinned), rescue boot installs a ttyS0 root autologin, apt gets gcc/make/libncurses-dev, native build, vmcheck.sh and looptest.py pass |
| Dell Unix SVR4 | QEMU (install and tests), 86Box (network) | **Done**: [testing/vm/svr4/](../testing/vm/svr4/README.md) — floppy install through the monitor, sources on a cpio floppy, native `cc -Xa` build, loopback `vmcheck.sh` passes; 86Box WD8013 network in [docs/build/svr4.md](build/svr4.md) |
| AIX 4.3.3 | Patched QEMU 3.0 (`40p`), from the archive.org item `aix433_qemu` | **Done**: [testing/vm/aix43/](../testing/vm/aix43/README.md) — ready-made image from archive.org (sha256 pinned), 40p Open Firmware on serial, sources on an ISO swapped through the monitor, xgcc build, vmcheck.sh passes |
| HP-UX 10.20 | QEMU `B160L` | **Done**: [testing/vm/hpux10/](../testing/vm/hpux10/README.md) — 1998 install-and-core CD, installer and first-boot questions driven over the serial console, gcc 12.4 cross compiler to PA-RISC assembly (`-lcur_colr`), HP-UX `as`/`cc` link, vmcheck.sh passes |
| HP-UX 11.11 | QEMU `B160L` | **Done**: [testing/vm/hpux11/](../testing/vm/hpux11/README.md) — four 2005 CDs, text wizard driven with lib/screen.py/expect.py, CD swaps through the monitor, first-boot set_parms; cross gcc 12.4, guest `as`/`cc`, vmcheck.sh passes (provision verified; full 95-minute install not re-run) |
| SunOS 4.1.4 | QEMU SPARCstation 5 | **Done**: [testing/vm/sunos4/](../testing/vm/sunos4/README.md) — SS-5 with the real PROM (`ss5.bin`), suninstall driven by install.py over ttya, gcc 2.95.3/make/mawk/ncurses built in the guest, vmcheck.sh passes; `up.sh` retries the occasional SS-5 boot stall after `dump on sd0b` |
| Minix 2.0.4 | QEMU | **Done**: [testing/vm/minix2/](../testing/vm/minix2/README.md) — stock i386 2.0.4 sets installed from scratch by install.py on the VGA console (read back from VGA memory at the CRTC start, typed with sendkey), TAZ sets as raw disks, ACK build, fakeapi on /dev/tcp, vmcheck.sh passes |
| QNX 6.2.1 | QEMU | **Done**: [testing/vm/qnx6/](../testing/vm/qnx6/README.md) — install CD, text installer driven over VGA with lib/vmcon.py, first-boot graphical video dialog clicked off Photon, text root login, rc.local NE2000/telnet, qpk dev tools from the CD, ntox86-gcc 2.95.3 build, vmcheck.sh passes |
| BeOS R5 | QEMU | **Done**: [testing/vm/beos/](../testing/vm/beos/README.md) — the free 5 PE Max Edition live disk booted from its Max floppy in QEMU 10 with an rtl8139, Network prefs driven through the desktop by a calibrated GUI script, telnet provisioning with Be's Developer Tools and ncurses 5.9 built in the guest, gcc 2.9 build and vmcheck.sh passes |
| OS/2 Warp 4.52 | QEMU | **Done**: [testing/vm/os2/](../testing/vm/os2/README.md) — CP2 Refresh two-CD install driven from a blank disk by install.py (text LVM walk, PM wizard dialogs and service checkboxes, GRADD trap worked around through recovery and a CONFIG.SYS rewrite to text-mode CMD), EMX 0.9d fix 04 and PDCurses 3.4 from an xfer ISO, native gcc 2.8.1 build, batch, fake MCP and TUI checks pass |
| OS/2 Warp 3 Connect | QEMU | **Done**: [testing/vm/os2w3/](../testing/vm/os2w3/README.md) — Blue Spine boot floppies (Disk0/Disk1) and Installation CD, text installer (Advanced, predefined partition, HPFS), PM installer driven by screendump/PS/2 mouse (System Configuration, Printer, Features, Advanced Options, Networking, TCP/IP product, No Adapter), recovery command line copies the fixed CONFIG.SYS (IBMIDECD.FLT for the CD, text-mode CMD), PCNTND driver from Warp 4.52 and MPTN SETUP.CMD, EMX 0.9d fix 04 and PDCurses 3.4 over an xfer ISO, native gcc 2.8.1 build, batch, fake MCP and TUI checks pass |
| OPENSTEP 4.2 | 86Box | **Done**: [testing/vm/openstep/](../testing/vm/openstep/README.md) — WinWorld User/Developer ISOs and floppies, 86Box 6.0 (shared `testing/vm/86box/Containerfile`) with pcnetpci on SLiRP telnet 2323, graphical install as README notes (EIDE ATAPI beta driver, Dual_EIDE table, Developer packages, text console, root/gork42, AMDPCnet32, rc.local network), mawk 1.3.3, ncurses 4.2, NeXT terminfo, `cc -posix -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP` build and `testing/vmcheck.sh` pass |
| NeXTSTEP 3.3 | 86Box | **Done**: [testing/vm/next33/](../testing/vm/next33/README.md) — 86Box `p55t2p4`, archive.org ISOs and floppies (an Adaptec 1542C disk/CD, WD8013EBT SLiRP, console on screenshots and keys, COM1 `File (COM)` to `/vm/ser.out`), data ISO with mawk and ncurses 4.2, guest rebuild, `testing/vmcheck.sh` passes (11 of 11) |
| AIX PS/2 1.3 | 86Box (PS/2 Model 80) | **Done**: [testing/vm/aixps2/](../testing/vm/aixps2/README.md) — 86Box Model 80 with the archive.org floppy media and NVRAM, source floppy in and result tar out on `/dev/rfd0`, MetaWare High C build (with `aixps2.c`'s curses `timeout()`), `testing/vmcheck.sh` passes (11 of 11) |
| Mac OS X 10.4 | QEMU `mac99` | **Done**: [testing/vm/tiger/](../testing/vm/tiger/README.md) — QEMU mac99 G4 512 MB in podman with the archive.org retail DVD (Xcode 2), ssh on 127.0.0.1:2328, graphical install as README notes, `cc` 4.0 build, `testing/vmcheck.sh` passes (11 of 11) |
| Mac OS X 10.3 Panther | QEMU `mac99` | **Done**: [testing/vm/panther/](../testing/vm/panther/README.md) — archive.org prebuilt qcow2, xinetd ssh enabled and Xcode Tools 1.5 installed over single-user/ssh, ssh on 127.0.0.1:2329, `cc` 3.3 build, `testing/vmcheck.sh` passes (11 of 11) |
| DOS, Windows 1.x to XP | QEMU, DOSBox-X | **Done (DOS and NT matrix re-run)**: [testing/vm/doswin/](../testing/vm/doswin/README.md) — fetch.sh (FreeDOS + packet drivers, MS-DOS/DR-DOS floppies, archive.org 9x/NT CDs; WinWorldPC media table with hashes), prep/run/reg scripts for MS-DOS, Win 1.x–3.x, 9x, NT 3.1–XP and the 16-bit build, `testing/dostest.py` passes for all nine 32-bit and seven 16-bit configurations (FreeDOS, MS-DOS 3.30/4.01/6.22, Windows 1.04/2.03/2.11/2.11-386/3.0/3.1 DOS boxes), and NT 4.0 Workstation, 2000 Professional and XP Professional SP3 passed the batch round trip and TUI (fake API, `fake98.py`, 1.8 `win32-legacy` build) after fresh unattended installs; Windows 95/98/Me and NT 3.1/3.51, the graphical 9x installs and DOSBox-X were last run by hand (notes in the progress log) and `testing/wintest.py`/`winspxtest.py` run on Windows or Wine |

UnixWare 2.1.2 and QNX 4.25 stopped at a licence key and need no
directory.

Where the notes for each VM are now: the progress log kept with the VMs
(install steps, pitfalls, the fixes the guests needed). It is the source
for each `README.md`.
