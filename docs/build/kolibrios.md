# gork on KolibriOS

Experimental: it builds, and it runs in QEMU against a fake API (Test,
below), TUI included. It has not been tried on real hardware.

gork for KolibriOS runs either way: with a task on the command line it
prints the answer in its console window and exits; without one it opens
the TUI in a console.obj window. There is no `fork`, no curses and no
shell worth using, so no `run_command` and no MCP, as on DOS and the
classic Mac.

## Build

`kobuild.sh` cross-compiles on a Linux host with `kos32-gcc` (gcc 5.4.0
for `mingw32`, from `Egor00f/KolibriOS-gcc-toolchain-data`) and the
newlib headers and libs from the kolibrios tree's `contrib/sdk`:

    sh kobuild.sh [OUT] [WORK]

It fetches the toolchain into `WORK` the first time (about 200 MB), or
uses one already there when `KOS32` names it. The result is
`OUT/gork-<version>-kolibrios.zip`: `gork.kex`, `gork.cnf`, this file and
the licence.  It needs `curl` and `7z`, and for the last step either `zip`
or `python3`: a slim container has `python3` and no `zip`, so the archive
is made with python's `zipfile` there and both forms give the same files.

Two things about the link are not optional. It is **static**: the dynamic
form wants `/sys/lib/libc.dll`, and the LiveCD's 1.44 MB ramdisk has no
room for it. And `kos32-objcopy -O binary` must run on the linker's
output: without it the image keeps its PE header, and KolibriOS refuses
the file with no message at all. A loadable image starts with `MENUET02`.

## Run

Put `gork.kex` and `gork.cnf` on a disk the system can read (`/hd0/1` is
the first hard disk), and start it with the task as its one argument:

    /hd0/1/gork.kex "what is in KOSTEST.TXT?"

`gork.cnf` is read from beside the program, as on DOS:

```
relay = 192.168.1.10:8443
api_key = sk-ant-...
model = claude-sonnet-4-5
```

The task is one argument, so quote it: the system splits the command line
on spaces. Without one, gork opens its TUI in a window of its own.

## The relay is required

**`relay` must be set, and something must be listening at it.** gork on
KolibriOS is built without TLS -- there is no OpenSSL here, and the only
crypto library in the tree (`mbedtls.def`) is a link stub for `tcc`, whose
`mbedtls.obj` ships nowhere -- so it cannot reach `api.anthropic.com`
directly. Without a `relay` it exits with `no relay set`; asked for one with
`tls:`, it says `this gork has no TLS ... reach it through a relay`.

So a relay is **mandatory** for the real APIs. [gork-relay][gr] is the one to
use: run it on another machine and point gork at it.

    gork-relay api.anthropic.com            # listens on 8443, plain HTTP

```
relay = 192.168.1.10:8443
```

Anything that speaks plain HTTP and forwards gork's POST to the API works
too -- a local model such as LM Studio's own server, or stunnel in client
mode -- because gork only ever opens a plain HTTP connection to `relay` and
sends `api_host`'s path through it. What it cannot do is TLS itself.

The address may be a **name or a number**: the resolver works (see below), so
`relay = lab:8443` is fine when the DNS server answers.

[gr]: https://github.com/yeold/gork-relay

## What the system gives gork

| gork needs | KolibriOS |
|---|---|
| C89 compiler | `kos32-gcc` on the host (cross-compiled) |
| BSD sockets | **no** — the socket ABI is `int 0x40` function 75, called from `kos.c` |
| `fork` | no: `GORK_NO_FORK`, `GORK_NO_MCP` |
| `select` | no: `relay.c` polls `recv` with `MSG_DONTWAIT` |
| curses | **no** — `koscurses.c` is the subset `tui.c` calls, on `console.obj` (`kosscreen.c`) |
| shell | none worth it: `GORK_NO_RUN` |
| `opendir`, `realpath`, `getcwd`, `putenv`, `getenv` | **no** — `kos.c` has them |

`kos.c` is the port's C library, as `barebox/libc.c` is for barebox and
`mac/glue.c` for the classic Mac. It is needed because the gcc/newlib SDK
is missing more than it looks: its `getenv` is a stub that returns NULL,
it has no `putenv`, no `opendir`/`readdir`, no `realpath`, no `getcwd`,
and its `open` reports every failure as `EACCES`, so a file that is
simply not there looks like one gork may not read.

Paths are `/sys/...`, `/hd0/1/...`, `/rd/1`. There are no symbolic links
and no permission bits, so `lstat` is `stat` and every file reads as
0644. A path with a doubled slash does not open, which is why the HOME
gork derives from `argv[0]` has its trailing slash taken off.

## Names: the resolver

`relay` may be a name. The stack has no lookup call, so `kos.c` sends one A
query over UDP to the DNS server the stack reports, and reads the answer
itself. Two things about it matter to whoever runs gork:

- **The network must be up before gork starts.** KolibriOS leases its address
  from DHCP, and the DNS server comes with the lease. A program started at
  once -- an `autorun.dat` line with delay 0 -- can ask before there is a
  lease, and then there is no DNS server to ask. gork then says
  `cannot resolve`. Give the line a delay (`/hd0/1/GORK "" 1200` waits 12 s),
  or use the address instead of the name.
- **A name that does not resolve is not a gork fault.** Check `dev 1` (not
  `dev 0`, which is the loopback) has an address and a DNS server:
  `int 0x40` function 76, protocol 1, `bh` = device, `bl` = 4 prints the
  server. The same call with `bl` = 2 prints the address.

## Test

`testing/kostest.py` boots the LiveCD in QEMU with an RTL8139, runs gork
against a fake API on the host, and reads the result back off the disk
image: a tool_use round trip, the TUI in its window, and the resolver.
It needs QEMU, `mtools` and the LiveCD ISO; see the script for where it
looks. `testing/koscheck.c` is a self-check of `kos.c` alone, built the
same way, for when the port itself is what is wrong.

**A second window took the keys, one boot in four.** The SDK's libc makes
an 80x25 console window of its own before `main` (the app header says
subsystem 3, so `__libc_init` calls `__init_conio()`), and `kosscreen.c`
used to call `con_init()` again, which made a *second* window. Two windows
of one thread: the desktop hands the keys to whichever it stacked on top,
and in some boots that was the empty one -- gork's pane drew fine and took
nothing. `kos_screen_init()` now reuses the libc's window (only
`con_set_title()`, no `con_init()`), measured on the pinned LiveCD: 11 of
11 boots took the keys, against roughly three of four before. `kostest.py`
still retries a check that comes up having done nothing at all, since a
guest that starts nothing is a separate, rarer flake.
