# AIX PS/2 1.3 in 86Box

AIX 1.3 for the IBM PS/2 (i386, 1992) in 86Box 6.0: an emulated PS/2
Model 80 (386DX/20, 8 MB, 200 MB ESDI disk, a WD8013EPA on SLiRP, which
AIX has no driver for) with a 3.5" floppy drive.  MetaWare High C R2.2g
builds gork with `aixps2.c` and System V release 3 curses, and the batch
checks (`testing/vmcheck.sh`, `testing/fakeapi.c`, `testing/mcp.sh`)
pass.

```sh
testing/vm/aixps2/fetch.sh      # AIX PS/2 1.3 floppies, 86Box 6.0, ROMs
testing/vm/aixps2/up.sh i       # blank 200 MB disk, 86box.cfg and NVRAM
# install AIX PS/2 1.3 by hand (below) into img/aix.img
testing/vm/aixps2/up.sh         # boot the configured disk (nvr/ NVRAM)
testing/vm/aixps2/provision.sh  # floppy, build, checks
```

`$GORK_VM/aixps2` holds `media/IBM AIX-PS2 1.3 (3.5)/` (the install
floppies for the starter, BOS, TCP/IP and the ADT; from the archive.org
item `operating-systems-all`, extracted from the SHA-256-pinned 7z in
`fetch.sh`), `86box/` (86Box 6.0 AppImage and ROMs v6.0),
`img/aix.img` (raw ESDI disk), `vm/86box.cfg`, `vm/nvr/` (the PS/2
Model 80 NVRAM from the hand-built machine, `nvr-configured2`),
`vm/fd0.img`, `shots/`, `xfer/`, `tools/`.

## 86Box machine and console

`86box.cfg`: machine `ibmps2_m80`, 386DX at 20 MHz, 8 MB RAM, 200 MB
ESDI disk at 63/16/400 cylinders on the MCA ESDI controller, 3.5" 2HD
floppy, WD8013EP/A NIC on SLiRP (the MAC is set to 55:bb:63), no sound.
The console is driven by keyboard through `key.sh` and read with
screenshots (`shot.sh`, `waitscreen.sh`): 86Box's mouse under Xvfb
produces unusable pointer motion, so the only pointer use is the
Media menu to swap the floppy (`disk.sh`, and the click sequence in
`provision.sh`).  Do not warm-reset the machine: the PS/2 hangs on a
blank screen; close the window (up.sh uses `close.py`) and start again.

AIX PS/2 boots with a floppy in drive A only sometimes, and an 86Box
menu insert during the boot hangs it on a blank screen, so `up.sh`
removes `fdd_01_fn` from `vm/86box.cfg` before every start and
`provision.sh` inserts the source floppy only after the boot.  The time
the PS/2 takes to reach `Console login:` depends on the load; the
typing loop retries.

## Installing AIX PS/2 1.3 (manual, floppy)

1. `up.sh i` makes a blank 200 MB `img/aix.img`, copies `86box.cfg`
   and the NVRAM from `nvr/`.
2. Boot with the first install floppy (Starter) in drive A (`disk.sh
   3.5_Starter.img` selects it from the Media > Floppy history; the
   first insert at power-on may need a retry), wait for the AIX
   installer, and install BOS, the ADT (development tools, which bring
   `cc`, `make` and curses) and TCP/IP onto the whole disk, naming the
   system `aixps2`.
3. Install the MetaWare C compiler from its diskette
   (`Metaware_C_Compiler.img`): without it `cc` only says "The C
   Compiler is not available on this system".  `installp` reads the
   floppies; this recipe's verified disk had it in the ADT image.
4. Set no root password (the console logs in as `root` without a
   prompt) and leave the console as a text login.  The network is not
   used: 86Box has no NIC that AIX PS/2 has a driver for, so
   provisioning goes by floppy and console.

The install itself is not scripted and was not re-run for this recipe;
`img/aix.img` for verification carries the hand-installed system.

## Provisioning

`provision.sh` (`VM_TARBALL=tar.gz` sends another tree) packs the
sources (`main.c relay.c tui.c mcp.c aixps2.c port.h relay.h tui.h
mcp.h acp.h a2a.h serline.h`, `cJSON/cJSON.*`, `testing/fakeapi.c`,
`testing/mcp.sh`, `testing/vmcheck.sh`, and `guest-build.sh`) as a
plain v7 tar into `$W/xfer/in.tar` and copies it into `vm/fd0.img` (a
1.44 MB 3.5" image).

After `up.sh` and 80 s the script picks the floppy from 86Box's Media >
Floppy history and then, until the guest has written its result to the
floppy, types on the console:

    root
    mkdir /u/w
    cd /u/w
    tar xvf /dev/rfd0; cd gork; sh guest-build.sh

The console cannot be read back in software and keys typed while the
PS/2 is booting are lost, so the whole sequence is repeated every ~25 s
and a stray `root` at the shell prompt is harmless.

`guest-build.sh`, running as root on the AIX console, compiles (in
`/u/w/gork`; MetaWare `cc` rejects `-o` with `-c` and needs the objects
in the current directory):

    cc -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -c main.c relay.c tui.c mcp.c aixps2.c cJSON/cJSON.c
    cc -o gork main.o relay.o tui.o mcp.o aixps2.o cJSON.o -lcurses -lm
    cc -o fakeapi testing/fakeapi.c

runs `sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh`, and
writes the result to `/dev/rfd0` as a tar holding `result.txt` between
the markers `PROVISION-BEGIN` and `PROVISION-END` (spelled in two
pieces in the script so the host's grep does not find them on the
input floppy).  The host reads `vm/fd0.img` with `tar xOf` and requires
`all checks passed`.  `aixps2.c` supplies what AIX PS/2 1.3 lacks:
`memmove`, `realpath`, `strtoul`, and curses' `waddnstr`, `hline` and
`timeout` (the last with `nodelay()` and `select()`); see also
`docs/build/aix.md`.

## What was verified when

On 2026-12-28 against the hand-installed disk (`~/.cache/gork-vm/aixps2/img/aix.img`, installed and configured per the steps above, with the MetaWare C compiler): `fetch.sh` from a fresh `GORK_VM` matched the pinned hashes, `up.sh` booted 86Box 6.0, and `provision.sh` inserted the source floppy, typed the login and build line on the console, built gork and `fakeapi` with MetaWare High C R2.2g (with `aixps2.c`'s `timeout()` and `testing/fakeapi.c` written for the old compiler), and passed all 11 `testing/vmcheck.sh` checks (`all checks passed`, read back from the result tar on `vm/fd0.img`).  MetaWare prints warnings for gork's sources but no errors; the build takes several minutes on the emulated 386DX/20.  The floppy install itself was not re-run.
