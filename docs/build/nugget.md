# gork on Nugget Linux 68K

gork for [Nugget Linux](https://github.com/ActionRetro/nugget-linux) runs on a Macintosh Plus, SE or Classic
(68000 at 7.83 MHz, 4 MB of RAM, no MMU) as a flat bFLT program.  It is
batch mode only: no `fork`, no curses, no MCP and no shell, so no
`run_command`, as on the classic Mac.  The file tools and the plain-HTTP
relay work through uClibc-ng's POSIX calls.

The port builds with the Nugget Linux cross toolchain
(crosstool-ng `m68k-macplus-uclinux-uclibc`, soft float, elf2flt) and was
checked on the host as a bFLT binary.  The live run in MAME `macplus` or
Snow needs an Apple Mac Plus ROM, which is not in this tree, so it is not
yet part of the automated suites; a run on real hardware has not been
tried.

## Run

Extract `gork-<version>-nugget.zip` and put `gork` somewhere writable, for
example `/tmp/gork` (the kernel's rootfs is read-only).  Copy `gork.conf`
to `/tmp/.gork.conf`, edit it, and make it readable only by you:

```sh
cp gork.conf /tmp/.gork.conf
chmod 600 /tmp/.gork.conf
export GORK_CONFIG=/tmp/.gork.conf
/tmp/gork --version
/tmp/gork "what is in /tmp/notes.txt?"
```

The sample settings:

```
relay = 192.168.1.10:8443
api_key = sk-ant-...
model = claude-sonnet-4-5
```

**A relay is required**: this build has no TLS.  Run
[gork-relay](https://github.com/yeold/gork-relay) on another machine
(`gork-relay api.anthropic.com` listens on 8443), or point `relay` at a
local model's plain HTTP server.

For Ethernet on a real Plus (Asante EN/SC or DaynaPORT), bring it up with
your address first:

```sh
eth-up 192.168.1.250
```

For SLIP on the printer port:

```sh
net-up 9600
```

Without `GORK_CONFIG`, gork reads `/root/.gork.conf` (`HOME` is `/root`),
which is on the read-only rootfs; `~/.gork/` holds skills and rules the
same way.  The working directory is where the shell is; `/tmp` is the
writable RAM disk.  Paths are limited to 256 bytes (`PATH_MAX`), and the
config's `allow` list is `:`-separated as on other Unix builds.

Because there is no `fork`, gork runs one task at a time.  `run_command`
is not offered; `GORK_ALLOW_RUN` does nothing.

## Build

`nuggetbuild.sh` cross-compiles on a Linux host:

    sh nuggetbuild.sh [OUT] [WORK]

It needs a Nugget Linux toolchain built from
[ActionRetro/nugget-linux](https://github.com/ActionRetro/nugget-linux)'s
`docker/` setup: `docker build -t macplus-build docker`, then
`docker run --rm -v macplus-xtools:/home/build/x-tools -v macplus-work:/home/build/work -v $PWD/docker:/scripts macplus-build /scripts/build-toolchain.sh`.
Name its prefix directory (the one holding `bin/`,
`m68k-macplus-uclinux-uclibc-gcc` and `flthdr`) in `NUGGET_TC`, or put its
`bin/` in `PATH`.  For the small thread-free C library their BusyBox and
apps use, run `docker/build-uclibc.sh` from that container and point
`NUGGET_SYSROOT` at `work/sysroot-bb`; otherwise the toolchain's own
sysroot is used.

The result is `OUT/gork-<version>-nugget.zip`: the flat `gork`, a sample
`gork.conf`, `README.md`, `LICENSE` and this file.  `gork` is compiled
with `-Os -m68000 -msep-data` and linked with
`-Wl,-elf2flt -Wl,-move-rodata`: uClibc's data goes through `a5` and the
GOT is patched from the bFLT relocation table.  `flthdr -s 8192` gives it
an 8 KB stack.  Nugget's flat loader gives a program one contiguous block
of a power of two for data + bss + stack, so the build prints that total
and warns if it passes 31 KB (31744 bytes), where a 32 KB block no longer
fits in a fragmented 4 MB machine.

The port itself is the `GORK_NUGGET` branch in `port.h`: it sets
`GORK_NO_FORK`, `GORK_NO_TUI`, `GORK_NO_MCP`, `GORK_NO_ACP`, `GORK_NO_RUN`,
`GORK_UNIX_NAMING` (keeping `.gork`/`.gork.conf`, `:` in `allow` and binary
stdio instead of the DOS names `GORK_NO_FORK` otherwise picks) and
`PATH_MAX 256`.

## Test

On the host, check the flat file's shape:

    python3 testing/nuggettest.py out/gork-<version>-nugget.zip

It checks the bFLT rev 4 header, the PIC GOT flag, that the relocation
table is present and inside the program, and that data + bss + stack fit
a 32 KB block.

The live check is the same batch workload as the other Unix systems,
`testing/vmcheck.sh GORK FAKEAPI` with `testing/fakeapi.c` built for
Nugget, in MAME's `macplus` driver (or Snow) on a release Nugget disk,
with the fake API and gork's relay reachable over SLIP or Ethernet.  It
needs the Mac Plus ROM and MAME; both are outside this repository.  The
Nugget project's `slip/mame-test.sh` and `mame/serial-bridge.py` show the
SLIP gateway and serial console wiring.
