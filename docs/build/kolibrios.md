# gork on KolibriOS

Experimental: it builds, and it runs in QEMU against a fake API (Test,
below). It has not been tried on real hardware, and it has no TUI.

gork for KolibriOS is a batch-mode program: give it the task on the
command line and it prints the answer in its console window. There is no
`fork`, no curses and no shell worth using, so no `run_command`, no TUI
and no MCP, as on DOS and the classic Mac.

## Build

`kobuild.sh` cross-compiles on a Linux host with `kos32-gcc` (gcc 5.4.0
for `mingw32`, from `Egor00f/KolibriOS-gcc-toolchain-data`) and the
newlib headers and libs from the kolibrios tree's `contrib/sdk`:

    sh kobuild.sh [OUT] [WORK]

It fetches the toolchain into `WORK` the first time (about 200 MB), or
uses one already there when `KOS32` names it. The result is
`OUT/gork-<version>-kolibrios.zip`: `gork.kex`, `gork.cnf`, this file and
the licence.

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
on spaces. There is no TUI, so a task is required.

## What the system gives gork

| gork needs | KolibriOS |
|---|---|
| C89 compiler | `kos32-gcc` on the host (cross-compiled) |
| BSD sockets | **no** — the socket ABI is `int 0x40` function 75, called from `kos.c` |
| `fork` | no: `GORK_NO_FORK`, `GORK_NO_MCP` |
| `select` | no: `relay.c` polls `recv` with `MSG_DONTWAIT` |
| curses | no: `GORK_NO_TUI`, `notui.c` |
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

## Test

`testing/kostest.py` boots the LiveCD in QEMU with an RTL8139, runs gork
against a fake API on the host, and reads the result back off the disk
image. It needs QEMU, `mtools` and the LiveCD ISO; see the script for
where it looks. `testing/koscheck.c` is a self-check of `kos.c` alone,
built the same way, for when the port itself is what is wrong.
