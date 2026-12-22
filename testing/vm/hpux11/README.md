# HP-UX 11i v1 (11.11) on PA-RISC in QEMU

gork on HP-UX 11i v1 (B.11.11) in QEMU's PA-RISC 1.1 B160L machine, from
the four September 2005 Mission Critical Operating Environment CDs.  No
usable C compiler runs on the emulated PA-RISC 1.1 machine (the bundled
`cc` is K&R only and the available gcc depots are PA-RISC 2.0), so gork
is cross-compiled to PA-RISC assembly on the host with gcc 12.4
(`--target=hppa1.1-hp-hpux11.11`, docs/build/hpux.md) and HP-UX's own
`as` and `cc` assemble and link it inside the guest.  `testing/vmcheck.sh`
runs in the guest.

```sh
testing/vm/hpux11/fetch.sh           # the four CDs, once
testing/vm/hpux11/up.sh i            # blank 8 GB disk, boot CD 1
testing/vm/hpux11/install.py         # installer, CD swaps, first boot
testing/vm/hpux11/up.sh              # boot the disk, log in root
testing/vm/hpux11/provision.sh       # sysroot, cross compiler, build, checks
```

`provision.sh` also runs boot itself if no working VM is up.

`$GORK_VM/hpux11` (default `~/.cache/gork-vm/hpux11`) holds
`dl/cd1.iso` .. `dl/cd4.iso` (archive.org
`hp-ux-11i-version-1-mission-critical-operating-environment-sept-2005`,
each sha256 pinned), `dl/gcc-12.4.0.tar.xz`, `disk.img` (raw 8 GB,
installed system), `cross/` (the built gcc 12.4 compiler),
`sysroot/usr/include` (copied out of the guest), `ser.log`/`ser.in`
(serial console), `mon.sock`, `x.iso` and `xfer/`.

- `fetch.sh` downloads the four CDs: `B7994-10044` to `B7994-10047`,
  `SEPT-2005_CD-{1..4}-of-4.iso`.  All four are needed even for the
  Base OS environment.
- `up.sh` starts QEMU (`qemu-system-hppa`, 512 MB, `-nographic`, SCSI
  disk at ID 6, CD at ID 2, tulip NIC on the user network) with the
  serial console on `$W/ser.sock` (`../lib/ser.py` logs to `ser.log` and
  types from `ser.in`).  `up.sh i` creates a blank 8 GB disk and boots
  CD 1; `up.sh` boots the installed disk, logs in `root` (no password)
  and sets `TERM=vt100`, 80x250.
- `install.py` drives the text installer with the screen parser
  (`lib/screen.py`) and `lib/expect.py`: terminal type 2 (VT100),
  `Install HP-UX`, Media only + Guided Installation, then tabs to
  `Next >` and presses it through every wizard step with the defaults
  (the environment offered is `HP-UX 11i Base OS-32bit`) and `Finish`.
  It swaps `cd2.iso` .. `cd4.iso` through the monitor when the installer
  asks for `Mission Critical OE: CDn`, then answers the first-boot
  `set_parms` dialogs (no geocustoms, no networking, host `hpux11`,
  time zone 4/4, clock correct, no root password) and logs in.  The
  install takes about 95 minutes under emulation, most of it the CIM
  repository.
- `build-cross.sh` downloads gcc 12.4 and builds only the compiler
  (`all-gcc`, `--without-headers --without-gnu-as --without-gnu-ld`) for
  `hppa1.1-hp-hpux11.11` in a `debian:sid` container with gcc's build
  dependencies.  gcc 12 is the last release that targets 32-bit HP-UX;
  gcc 13 dropped it.
- `provision.sh` copies `/usr/include` out of the guest onto a 32 MB raw
  tar disk hot-plugged as SCSI ID 5 (`tar cf /dev/rdsk/c0t5d0 include`),
  builds the cross compiler if missing, compiles `main.c relay.c tui.c
  mcp.c cJSON/cJSON.c` and `testing/fakeapi.c` to `.s` (flags
  `-DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -mno-gas -std=gnu89`), and puts
  the `.s` files, `vmcheck.sh`, `mcp.sh` and short
  `unpack.sh`/`build.sh`/`test.sh` scripts on a cdfs ISO swapped into the
  CD drive through the monitor.  The guest assembles with
  `/usr/ccs/bin/as`, links `cc ... -lcurses -lm` (and `fakeapi` with
  `-lnsl_s -lm`) and runs `testing/vmcheck.sh ./gork ./fakeapi ./mcp.sh`.
  Console lines are kept short: anything long lives in scripts on the
  ISO.  The console width is set to 250 columns: 11.11's tty cuts input
  lines at 80 else, splitting the script marker.

Notes: the first boot has no network configured (the `set_parms` answer
is no); the checks use the fake API on loopback.  For manual network
tests: `ifconfig lan0 10.0.2.15 netmask 255.255.255.0 up; route add
default 10.0.2.2 1`.  The CD mount is `mount -F cdfs -o ro,cdcase
/dev/dsk/c0t2d0 /cdrom`.  `/usr/ccs/bin/as` and `cc` are the system's
assembler and linker; the cross compiler imports only millicode and
`__errno`.  ACP is off: the cross build passes `-DGORK_NO_ACP` as on
10.20.

Checked on 2026-12-22: the provision path (sysroot extraction, gcc 12.4
cross, assembly build, fakeapi and all 11 `vmcheck.sh` checks pass)
against the recorded installed disk; `install.py`'s wizard path was
checked from a blank 8 GB disk to the start of `swinstall`, and the
95-minute install and first-boot `set_parms` answers were not re-run
end to end in this check (they come from the October 2026 install).

To stop: `podman rm -f gork-vm-hpux11` (or kill the pid in `$W/qemu.pid`
when QEMU runs on the host).
