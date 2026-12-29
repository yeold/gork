# DOS and Windows 1.x to XP

One recipe directory for the DOS/Windows family: FreeDOS, MS-DOS, DR-DOS,
Windows 1.x-3.x (the DOS `gork.exe` in a DOS box), 95/98/Me (the
`win32-legacy` `gork.exe`), and NT 3.1/3.51/4.0/2000/XP (the same, plus
`gorknt3.exe` for NT 3.1/3.5).  The test runners are
[testing/dostest.py](../../dostest.py), [testing/wintest.py](../../wintest.py)
and [testing/winspxtest.py](../../winspxtest.py); the images are made by
QEMU (and DOSBox-X for an 8086/286) with the scripts here.

Unlike the Unix VMs this is not one disk with one `provision.sh`: the
family is a matrix of DOS versions, Windows installs and two builds.  The
hand-run matrix and what each system found is in
`memory-bank/reference/PROGRESS-full-2026-10-13.md` (not on GitHub).
`provision.sh` here builds the 32-bit DOS zip from this tree and runs the
FreeDOS configuration; the other rows are commands below.

```sh
testing/vm/doswin/fetch.sh base         # FreeDOS, MS-DOS 6.22/DR-DOS floppy 1
testing/vm/doswin/fetch.sh all          # also the archive.org Windows CDs
testing/vm/doswin/provision.sh          # build dos.zip, run dostest on FreeDOS
testing/vm/doswin/up.sh                 # shell in the container (media /vm, repo /vm/src)
testing/vm/doswin/up.sh bash /vm/src/testing/vm/doswin/regall.sh
                                        # build both zips, run reg.sh and reg16.sh
testing/vm/doswin/up.sh bash /vm/src/testing/vm/doswin/reg.sh /vm/out/gork-1.8-dos.zip
```

`$GORK_VM/doswin` (default `~/.cache/gork-vm/doswin`) is the VM directory,
mounted at `/vm` in the container `gork-vm-doswin` (image
`gork-vm-doswin` from `Containerfile`: Debian bookworm QEMU x86, 7z,
mtools, cabextract, netpbm, python3, the DJGPP download tools and i686
mingw-w64 for `winbuild.sh`); this repository is mounted at `/vm/src`.
The scripts keep the paths the images were built with: `/vm/DIR/` for each
VM, `/vm/mon.sock` for the QEMU monitor, `/vm/stop` to stop a run loop;
the scripts themselves are in the repository, at
`/vm/src/testing/vm/doswin/` inside the container (the hand volume had
them at `/vm`).
`m.py` drives the monitor (`key`, `type`, `shot` PNG, `text`);
`fake98.py`/`fake95.py` are the fake APIs for the 9x runs; `reg.sh`,
`reg16.sh`, `regq.sh` run the DOS matrix after building both zips.

## Media

`fetch.sh base` downloads and checks (SHA-256): FreeDOS 1.3
`FD13-FloppyEdition.zip`, Crynwr's NE2000 packet drivers, `ipxodi-2.zip`,
`odipkt24.zip`, `jemm.zip`, and install disk 1 of MS-DOS 6.22
(archive.org `disk-1_202101`) and DR-DOS 7.03 (archive.org `drdos-703`,
first 1474560 bytes of `DISK01.144`).  `fetch.sh win` downloads the
archive.org CDs and checks the archive's SHA-1 (the item metadata has no
SHA-256):

| Needs | Destination in `$W` | archive.org item and file | SHA-1 |
|---|---|---|---|
| 98 SE | `w98.iso` | `windows-98-se-isofile`, `Windows 98 Second Edition.iso` | `fa040cd3f7fd472e9612b1721bc72d7b82538450` |
| 95 OSR2 | `95/w95.iso` | `win-95-osr-2`, `Win95 OSR2.ISO` | `9df2bed9ec22e7e3591eada39051349bfa142055` |
| first 95 | `95a/cd.iso` | `win95_202004`, `Win95.iso` | `30bcb51d56f63a3ae8946075adbc4270352d0f52` |
| NT 3.51 | `nt351/nt351.iso` | `ntwks351_iso`, `NTWKS351.iso` | `4d3a89640d64b0dbaed4174ff6924f59934f97f6` |
| NT 4.0 | `nt4/nt4.iso` | `WindowsNTWorkstation4_201708`, `Windows NT 4.iso` | `7061f78c7c5524a19c38e9a5e7c69a79f21920de` |
| 2000 Pro | `2k/cd.iso` | `win2kproiso`, `Windows 2000 Professional.ISO` | `d0b0ad044a5c7cb62553301f8c5ec19a9c636223` |
| XP Pro SP3 | `xp/cd.iso` | `WinXPProSP3x86`, `en_windows_xp_professional_with_service_pack_3_x86_cd_vl_x14-73974.iso` | `66ac289ae27724c5ae17139227cbe78c01eefe40` |

Product keys are on the archive.org item pages (not in this repository).

WinWorldPC media (product pages list `/download/<id>` pages that redirect
to `dl.winworldpc.com`) is not fetched: put the .7z/ISO where the scripts
expect it and check the SHA-256 from the volume:

| Destination | WinWorldPC product | SHA-256 |
|---|---|---|
| `w31/win31.7z` | Windows 3.1 | `1669bd0a505024ed1b852c1d77a71fcbcbd6dcf4fddd78163e780c7778225cd5` |
| `w31/dos622.7z` | MS-DOS 6.22 | `79b06fb0a723c7b61a8eda5d62df0041c55e4a84f97764ec4f14a96ff62407e7` |
| `wold/w30.7z` | Windows 3.0 | `1cf2d7f93aa7498d0454302c7959b01ca11dde5d28d357c8b52e5f9195455ff6` |
| `wold/w203.7z` | Windows 2.03 | `04a912e6b1f321004160d4898425c5b661d42d780985c0d84093c689b86e6bd5` |
| `wold/w211.7z` | Windows 2.11/286 | `b682783faac6daeb468b2c9db07ec24371cfb9eb73836a2f542742b9dbbbc5a0` |
| `wold/w211-386.7z` | Windows/386 2.11 | `ba798a9c4662a189c2df975c2a9fe95291a561c009b55c5b8f9f6a7f7e63ff29` |
| `wold/w104.7z` | Windows 1.04 | `fb7eadb26176b16e08fb70e449099c5d8ad449e1d690451dcacbe9a552d2251f` |
| `wold/dos401.7z` | MS-DOS 4.01 | `accc324ce42a72502ae3f8761959eeebb29d3298c9ac58f42f936636cb58df9e` |
| `nt31/nt31.7z` | Windows NT 3.1 Workstation | `d10f9c35bf656e2cca7351518628ba19179540af1b090d61d322b670930b2894` |
| `me/cd.iso` | Windows Me (4.90.3000) (OEM Full) | `aa7b36e0249e3fe4f100a976a98d2e06f94635cbd6b247610001a4f37ccb67c4` |

## DOS and the DOS boxes

Build the two zips with `sh dosbuild.sh out work` (32-bit DJGPP) and
`sh dos16build.sh out work` (16-bit Open Watcom) from the source tree, on
the host or in `up.sh`.  `dostest.py` takes the zip and boots a 1.44 MB
DOS floppy or FreeDOS with QEMU, an NE2000 and a fake API on 10.0.2.2.
`GORK_DOS_FLOPPY` selects the DOS, `GORK_DOS_SMALL_DISKS=1` the old
geometry for MS-DOS 3.30/4.01, DR-DOS 7.03 and Windows 1/2; the
`GORK_DOS_WINDOWS` directory is the installed `WINDOWS` directory, copied
off with `mcopy` and put in place with `prep*` (Windows 1/2 run in real
mode on MS-DOS 3.30/4.01, Windows 3.x in 386 enhanced mode on MS-DOS
6.22).  `reg.sh ZIP` runs nine configurations: FreeDOS with SPX (needs
`/vm/relay/gork-relay`), MS-DOS 6.22, 4.01 and 3.30, Windows 3.1 and 3.0
on 6.22, 2.11 and 2.03 on 4.01, and 1.04 on 3.30.  `reg16.sh ZIP16` runs
the 16-bit build in FreeDOS (also DHCP), MS-DOS 3.30/6.22, Windows
2.11/386 on 4.01, 1.04 on 3.30 and 3.1 on 6.22.  `testing/dosboxtest.py`
runs the 16-bit zip in DOSBox-X as an 8086 and a 286 when DOSBox-X is
installed (uses dostest.py's downloads and packet driver).

The install steps for the old Windows are in the progress log, and the
scripts here are the ones that made their images:
`prepw31.py` (Windows 3.1, unattended Setup on MS-DOS 6.22),
`prepwold.py NAME` (3.0/2.x/1.x images from the floppies, then Setup by
hand per the notes), `prepold4.py NAME` (the same on MS-DOS 4.01; 2.03
hangs on MS-DOS 6.22), `prep9x.py DIR SRC KEY` / `prep.py` / `prep95.py`
and `prepme.py` (Windows 9x images), `prepnt.py`, `prepnt351.py`,
`prepnt31.py`, `prepnt5.py` (NT setups), with `run.sh`, `run9x.sh`,
`run95.sh`, `runme.sh`, `runw31.sh`, `runwold.sh`, `runnt.sh`,
`runnt351.sh`, `runnt31.sh`, `runnt5.sh`; `stop.sh`, `stop95.sh`,
`stopnt.sh` stop them.  Each installer is graphical or asks a few
questions; the notes in PROGRESS-full record every dialog and key.

## Windows (win32-legacy and NT 3)

Build `out/gork-<version>-win32-legacy.zip` with `sh winbuild.sh out work`
(MinGW i686 PDCurses; also `gorknt3.exe` for NT 3.1/3.5).  On Windows or
under Wine: `python3 testing/wintest.py wine gork.exe` (batch checks and
the TUI; with `GORK_RELAY` the SPX check; `testing/winspxtest.py` for
Windows SPX).  Checked by hand on: NT 3.1 (with `gorknt3.exe`), NT 3.51
(`msvcrt.dll` beside it; CPU 486), first Windows 95 and 95 OSR2 (both
need `msvcrt.dll`; OSR2 needs `-icount`), 98 SE, Me (OEM CD), NT 4.0
(`-cpu pentium`, NE2000 ISA IRQ 3), 2000 Pro (`-win2k-hack`, CPU
`qemu32`) and XP Pro SP3 (`qemu32`).  `prep*` builds `boot.img`/`d.img`/
`c.img`/`sif.img` from the media as the notes describe; `run*.sh` starts
QEMU in a loop until `stop` exists and `m.py` drives the monitor (typing
keys and grabbing PNG screenshots from `/vm/mon.sock`).  The results in
that hand matrix were all with the released v0.10-beta / v1.0 `gork.exe`.

## What was verified when

On 2026-12-29 against this tree (1.8), the unattended Windows rows:
Windows NT 4.0 Workstation, Windows 2000 Professional and Windows XP
Professional SP3 were installed fresh in QEMU from the archive.org CDs
(`fetch.sh win`) using `prepnt.py` and `prepnt5.py`, with the
`win32-legacy` zip built by `winbuild.sh` in the Containerfile (now on
`debian:stable`, whose mingw-w64 can build `gorknt3.exe`).  Each passed
the hand batch round trip (`TNT.BAT` from a floppy, `fake98.py` on
10.0.2.2:8098): `--version` = `gork 1.8`, the ten tool calls (both
`read_file` spellings, `write_file`, `edit_file`, the refused escapes,
`list_dir`, `echo hello`, `ver`, `dir /b`) and `PONG from the fake API`;
and the TUI: trust prompt, `gork 1.8` title and header at `fake.local`,
rules from GORK.md, reply, the write/edit/run approvals, those commands
from the TUI, and `/quit` back to `C:\work>`.  NT 4 was installed with
`runnt.sh -boot order=a` for the DOS phase and then `-boot order=c`
(`-cpu pentium`, NE2000 at 0x300 IRQ 3); 2000 with `CPU=qemu32 ... -win2k-hack`
and XP with `CPU=qemu32`, both unattended.  Windows 95/98/Me and NT
3.1/3.51, DOSBox-X and some 3.x configurations were not re-run in this
pass.

On 2026-12-29 against this tree (1.8): the media from the hand volume
`w98vm` (`w31`, `wold`, `relay`) were copied into `$GORK_VM/doswin` and
`fetch.sh base` was run; the container image built from `Containerfile`
(now with `xz-utils`, which `dos16build.sh` needs) and built both
`gork-1.8-dos.zip` and `gork-1.8-dos16.zip`.  `reg.sh` printed `all DOS
checks passed` for all nine 32-bit configurations (FreeDOS 1.3 with SPX
through gork-relay, MS-DOS 6.22, 4.01, 3.30, Windows 3.1 on 6.22, 3.0 on
6.22, 2.11 on 4.01, 2.03 on 4.01, 1.04 on 3.30) and `reg16.sh` for all
seven 16-bit ones (FreeDOS 1.3 and its DHCP run, MS-DOS 3.30, 6.22,
Windows 2.11/386 on 4.01, 1.04 on 3.30, 3.1 on 6.22).  The 32-bit
Windows 1.04 row failed once in `check_stream` — after `check_run` the
guest took no more keys for that check — and passed when run again.
Windows 95/98/Me and NT 3.x, the graphical installs there and
DOSBox-X were not re-run: their scripts are the ones from the hand
volume; the old hand matrix results for them are in the progress log
(memory-bank on dev).

On 2026-12-28 against this tree (1.7.3): `fetch.sh base` downloaded and
checksum-verified all seven base files; the container image built from
`Containerfile`; `provision.sh` built
`/vm/out/gork-1.7.3-dos.zip` with `dosbuild.sh` and ran `dostest.py` on
FreeDOS 1.3 — `all DOS checks passed`.  The same zip with
`GORK_DOS_FLOPPY` set to MS-DOS 6.22's disk 1 also printed `all DOS
checks passed`.
