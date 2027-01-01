# Plan 9 Fourth Edition (386) in QEMU

gork on Bell Labs' last Plan 9, 4e (2002), through its APE POSIX
environment: batch mode, MCP on stdio and the TUI (`p9curses.c`, ANSI on
`/dev/cons`). The 9front port lives in [../9front/](../9front/README.md);
the build recipe is in [docs/build/plan9.md](../../../docs/build/plan9.md).
This directory installs 4e from the 9p.io CD, builds gork and runs the
batch checks and the TUI test.

```
testing/vm/plan9-4e/fetch.sh                 # CD from 9p.io, build the ISOs (once)
GORK_VM=~/.cache/gork-vm sh testing/vm/plan9-4e/up.sh install
GORK_VM=~/.cache/gork-vm python3 testing/vm/plan9-4e/install.py   # ~25 min
GORK_VM=~/.cache/gork-vm testing/vm/plan9-4e/up.sh                # boot the installed disk
GORK_VM=~/.cache/gork-vm testing/vm/plan9-4e/provision.sh         # build, vmcheck, TUI
```

`GORK_VM` is the base directory; this VM's work directory is
`$GORK_VM/plan9-4e` (default `~/.cache/gork-vm/plan9-4e`): the CD
images, `plan9.img` (2 GiB raw disk), `ser.log`/`ser.in` (serial
console), `mon.sock` (QEMU monitor), `xfer/` (files the guest fetches).

## Installing 4e

`fetch.sh` downloads `plan9.iso.bz2` (sha256 pinned), decompresses it and
derives two copies:

- `plan9-serial.iso`: `console=0` uncommented in the two embedded
  `plan9.ini`s (boot image and `sys/lib/dist/pc/plan9.ini.cd`), so 9load,
  the installer and the installed system talk on the serial line. The
  download itself is not modified.
- `plan9-dist.iso`: the distribution tree in Plan 9's own mk9660 format.
  The stock CD cannot be read by the installer's 9660srv in this VM (`ls:
  .: bad character in file name: '3\x02'`), so `p9iso.py` extracts the
  real names and modes from the stock CD's System Use Area and
  `mkp9iso.py` writes them into a new ISO in the same format. (A FAT or
  ext2 copy loses Plan 9 names like `rc/bin/a`/`a:`, `aux`, `con`, or case
  pairs; a Rock Ridge ISO trips 9660srv on case pairs such as `c3`/`C3`;
  and `mountdist` computes `$ext2` but forgets it in the
  `Distribution disk` prompt.)

`up.sh install` boots the serial CD as sdD0 and the distribution ISO as
sdD1 with a blank `plan9.img` as sdC0, and stops at the CD's startup
menu. (It refuses an installed disk: 9load on the CD scans sdC0 first,
finds the installed 9fat `plan9.ini` and boots it instead of the menu, so
delete `plan9.img` to install fresh.) `install.py` then drives the
installer over the serial console:
every default except disk `sdC0`, the distribution disk
`/dev/sdD1/data`, archives `/`, and boot method `plan9`. `copydist` is
the slow part (about 25 minutes under TCG). `finish` halts the kernel.
The installed 9fat `plan9.ini` already has `console=0`,
`bootfile=sdC0!9fat!9pcf` and `bootargs=local!#S/sdC0/fossil`, but no
`nobootprompt`, so the kernel asks `root is from` (Enter takes the
default fossil) and `user[none]:` (type `glenda`).

## Booting, building and testing

`up.sh` (no argument) boots `plan9.img`, answers those two prompts and
waits for the `term%` rc prompt. `termrc` brings up loopback and DHCP
(10.0.2.15; host 10.0.2.2) by itself. `provision.sh` tars the tree
(main, relay, mcp, tui, p9curses, plan9, cJSON, headers, testing/),
serves `$W/xfer` over HTTP, and has the guest fetch and run `build.rc`:
`pcc -DGORK_PLAN9 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -DGORK_NO_A2A
-D_POSIX_SOURCE -D_BSD_EXTENSION -D_SUSV2_SOURCE
-D_C99_SNPRINTF_EXTENSION` on each file and on `cJSON/cJSON`, then links
`gork` into `/usr/glenda/w` (4e `pcc` writes `.8` objects). `check.rc`
builds `fakeapi` and runs `ape/psh -c 'HOME=... sh testing/vmcheck.sh
./gork ./fakeapi ./testing/mcp.sh'`: all ten checks pass (the symlink
check is skipped, Plan 9 has no symbolic links).
`tuitest.py` then drives the TUI from the host over the serial console
(trust prompt, `hi`, `PONG`, `/quit`).

Notes:
- Live in `/usr/glenda/w`; boot takes about 20 s and the build about a
  minute under TCG.
- rc has no double quotes: put longer commands in an rc script under
  `xfer/` and `hget ... | rc` it.
- `HOME` is set only inside `ape/psh`, and `/bin/sh` exists only there:
  `vmcheck.sh` and `run_command` need `ape/psh`.
- 4e's APE lacks `mkstemp`; `plan9.c` supplies it. Its `fork()` keeps the
  parent's note group, so the MCP child calls `setsid()` (otherwise
  `mcp_stop`'s `kill()` hits gork's shell too). For the same reason
  `tuitest.py` cleans up fakeapi with `echo kill > /proc/PID/ctl`, not
  `/proc/PID/note`.
- Not tried: a real 386, drawterm/rio (`gork` under `vt(1)`), and the
  installer's network distribution route.

To stop: `podman rm -f gork-vm-plan9-4e` (or kill the pid in
`$W/qemu.pid` when QEMU runs on the host), and `kill $(cat
$W/httpd.pid)` for the host HTTP server.
