# 9front 11952 (amd64) in QEMU

gork on Plan 9: batch mode and a TUI (ANSI escapes on `/dev/cons`,
`p9curses.c`; no curses library), `plan9.c` supplies `realpath`, MCP on
stdio and HTTP. The build recipe is in [docs/build/plan9.md](../../../docs/build/plan9.md); this directory rebuilds
the VM, runs the same batch checks as the other systems and drives the
TUI over the serial console.

```
testing/vm/9front/fetch.sh              # the image, once (9front.org, sha256 checked)
GORK_VM=~/.cache/gork-vm testing/vm/9front/up.sh          # boot to the rc prompt
GORK_VM=~/.cache/gork-vm testing/vm/9front/provision.sh   # build, vmcheck.sh, TUI check
```

`GORK_VM` is the base directory; this VM's work directory is
`$GORK_VM/9front` (default `~/.cache/gork-vm/9front`): the qcow2,
`ser.log` (serial console), `ser.in` (its input FIFO), `mon.sock`
(QEMU monitor), `qemu.log`, `xfer/` (the files the guest fetches).

- `fetch.sh` downloads `9front-11952.amd64.qcow2.gz` into `$W` and unpacks
  `9front.qcow2`. 9front publishes no checksums; the sha256 is the one
  verified on 2026-10-20.
- `up.sh` boots it with `testing/vm/lib/vm.sh` (QEMU on the host, or
  podman with `testing/vm/lib/Containerfile.qemu`): pc machine, 1 GB,
  virtio disk and net, no display, serial on `$W/ser.sock`.
  `testing/vm/lib/ser.py` logs the console and feeds `$W/ser.in`.
  `up.sh` takes the three boot prompts (bootargs, `user[glenda]`, the
  `term%` rc prompt) and brings the network up: `ip/ipconfig` (DHCP,
  10.0.2.15, host 10.0.2.2) and `ip/ipconfig loopback /dev/null 127.1`.
  The image already has `console=0` in its plan9.ini, so the console is
  the serial line (rio has no display and exits).
- `provision.sh` tars the working tree (main, relay, mcp, tui, p9curses,
  plan9, cJSON, headers, testing/), serves `$W/xfer` over HTTP on the
  host's 127.0.0.1:8000 (the guest's 10.0.2.2:8000), and has the guest
  `hget` and run `build.rc`: pcc for each file with
  `-DGORK_PLAN9 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -DGORK_NO_A2A`
  (`-DGORK_NO_ACP`/`-DGORK_NO_A2A` are required: `main.c` does not link
  without acp.c/a2a.c otherwise), then links `gork` into `/usr/glenda/w`.
  `check.rc` builds `fakeapi` in the guest, then runs
  `ape/psh -c 'HOME=... sh testing/vmcheck.sh ./gork ./fakeapi
  ./testing/mcp.sh'`: all eleven batch checks (version, reply,
  write_file, list_dir, run_command, confinement, timeout, the timed-out
  command gone, MCP on stdio, request timeout) pass.
- `tuitest.py` (run by provision.sh after check.rc) drives the TUI from
  the host: it starts `fakeapi` and gork (under `ape/psh`, `TERM=vt100`)
  in the guest, answers `Trust this directory?`, waits for the
  `Enter send` hint, types `hi`, reads `PONG from the fake API` from the
  serial log, sends `/quit` and waits for the shell to come back. The
  console is a VT100 to `testing/vm/lib/screen.py`; `LINES`/`COLS`
  default to 24x80.

Notes:
- Live in `/usr/glenda/w`; `up.sh` leaves a booted VM at `term%` in about
  40 s, and the build takes about a minute (TCG, one or two vCPUs). `KVM=1`
  on a host with `/dev/kvm` speeds it up.
- rc has no double quotes: put longer commands in an rc script under
  `xfer/` and `hget ... | rc` it (that is what provision.sh does).
- `HOME` is set only inside `ape/psh`, and `/bin/sh` exists only there:
  `vmcheck.sh` and `run_command` need `ape/psh`.
- Plan 9 has no loopback up at boot: `ip/ipconfig loopback /dev/null 127.1`
  (up.sh does it) or `127.0.0.1` refuses connections.

To stop: `podman rm -f gork-vm-9front` (or kill the pid in `$W/qemu.pid`
when QEMU runs on the host), and `kill $(cat $W/httpd.pid)` for the host
HTTP server.
