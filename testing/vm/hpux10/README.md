# HP-UX 10.20 on PA-RISC in QEMU

gork on HP-UX 10.20 (B.10.20) in QEMU's PA-RISC 1.1 B160L machine, from
the 1998 install-and-core CD.  The bundled `cc` is K&R only, so gork is
cross-compiled to PA-RISC assembly on the host with gcc 12.4
(`--target=hppa1.1-hp-hpux10.20`), and HP-UX's own `as` and `cc` assemble
and link it inside the guest ([docs/build/hpux.md](../../../docs/build/hpux.md)).
Batch mode, the TUI on the serial console and MCP pass; `testing/vmcheck.sh`
runs in the guest.

```sh
testing/vm/hpux10/fetch.sh           # the 1998 CD, once
testing/vm/hpux10/up.sh i            # blank 2 GB disk, boot the CD installer
testing/vm/hpux10/install.py         # installer and first-boot questions
testing/vm/hpux10/up.sh              # boot the disk, log in root
testing/vm/hpux10/provision.sh       # sysroot, cross compiler, build, checks
```

`provision.sh` also runs the install itself if no working VM is up.

`$GORK_VM/hpux10` (default `~/.cache/gork-vm/hpux10`) holds `dl/cd1-2020.iso`
(archive.org `hpux_20200510`, sha256 pinned), `dl/gcc-12.4.0.tar.xz`,
`disk.img` (raw 2 GB, installed system), `cross/` (the built gcc 12.4
compiler), `sysroot/usr/include` (copied out of the guest),
`ser.log`/`ser.in` (serial console), `mon.sock`, `x.iso` and `xfer/`.

- `fetch.sh` downloads the 1998 CD (part B3782-10456, installer rev 10.3).
  The 1996 Install-and-Core and 1997 ACE CDs find no disk on QEMU's
  B160L: no driver for its 53C895A.
- `up.sh` starts QEMU (`qemu-system-hppa -M hppa`, 512 MB, `-nographic`,
  SCSI disk at ID 6, CD at ID 2, tulip NIC on the user network) with the
  serial console on `$W/ser.sock` (`../lib/ser.py` logs to `ser.log` and
  types from `ser.in`).  `up.sh i` creates a blank disk and boots the CD;
  `up.sh` boots the installed disk, logs in `root` (no password) and sets
  `TERM=vt100`, 80x24.
- `install.py` drives the installer: terminal type 2 (VT100), no
  networking at install, standard whole-disk non-LVM layout (1536 MB root
  and 512 MB swap), default basic configuration (CDE Runtime, no 10.20
  Networking ACE), no interactive SD-UX.  The installer's second swinstall
  phase ends with an RPC agent timeout and removes the ACE bundle; the
  core OS and kernel are installed, and it reboots by itself.  The script
  then answers set_parms on first boot: host `hpux10`, MET-1METDST, no
  root password, IP `10.0.2.15`, mask `255.255.255.0`, gateway
  `gateway`/`10.0.2.2`, no DNS/NIS, skip font server, and logs in.
- `build-cross.sh` downloads gcc 12.4 and builds only the compiler
  (`all-gcc`, `--without-headers --without-gnu-as --without-gnu-ld`) for
  `hppa1.1-hp-hpux10.20` in a `debian:sid` container with gcc's build
  dependencies.  Its rejects: PA-RISC 2.0 and 64-bit do not run on the
  B160L; gcc 13 dropped 32-bit HP-UX.
- `provision.sh` copies `/usr/include` out of the guest onto a raw tar
  disk hot-plugged as SCSI ID 5 (`tar cf /dev/rdsk/c0t5d0 include`), builds
  the cross compiler if missing, compiles `main.c relay.c tui.c mcp.c
  cJSON/cJSON.c` and `testing/fakeapi.c` to `.s` (flags `-DGORK_TUI
  -DGORK_MCP -DGORK_NO_ACP`, `-isystem sysroot/usr/include/curses_colr`
  and `-lcur_colr` for colour curses, `-mno-gas`), and puts the `.s`
  files, `vmcheck.sh`, `mcp.sh` and short `unpack.sh`/`build.sh`/`test.sh`
  scripts on a cdfs ISO swapped into the CD drive through the monitor.
  10.20's cdfs ignores Rock Ridge and gives 8.3 lower-case names, so
  `cjson.s` is renamed to `cJSON.s` in the guest.  The guest assembles
  with `/usr/ccs/bin/as`, compiles the empty `__main(){}` with its `cc`
  (gcc's 10.20 target calls `__main` at the start of `main`), links with
  `cc ... -lcur_colr -lm`, builds `fakeapi` the same way and runs
  `testing/vmcheck.sh ./gork ./fakeapi ./mcp.sh`.  Console lines are kept
  short: anything long lives in the scripts on the ISO.

Notes: 10.20's terminal type is `vt100`, and `TERM=vt100` gives the TUI on
the serial console.  The CD mount is `mount -F cdfs -o ro,cdcase
/dev/dsk/c0t2d0 /cdrom`.  `/usr/ccs/bin/as` and `cc` are the system's
assembler and linker; the cross compiler imports only millicode and
`__errno`.

To stop: `podman rm -f gork-vm-hpux10` (or kill the pid in `$W/qemu.pid`
when QEMU runs on the host).
