# Building gork on Tru64 UNIX

Back to [all systems](../BUILD.md).

**Tru64 UNIX 5.1B (Rev 2650)** on Alpha, in the ES40 emulator
([ES40-Emu/es40](https://github.com/ES40-Emu/es40) 0.96) on Linux. The
system's own `cc` (Compaq C 6.5-011) builds gork with no source change,
and its curses gives the TUI.

## Build

Copy the source to the Tru64 system (a CD, or the network: the ES40
slirp NIC works with a static address, see below). With `cc`:

Batch mode only:

```sh
cc -O -DGORK_VERSION='"5.1B"' -D'NAN=sqrt(-1.0)' \
   -DGORK_NO_TUI -DGORK_NO_MCP -DGORK_NO_ACP -DGORK_NO_A2A \
   -o gork main.c relay.c cJSON/cJSON.c -lm
```

TUI and MCP on stdio (the system `curses` and `mcp.c`):

```sh
cc -O -D'NAN=sqrt(-1.0)' -c relay.c -o relay.o
cc -O -D'NAN=sqrt(-1.0)' -c cJSON/cJSON.c -o cJSON.o
cc -O -c tui.c -o tui.o
cc -O -c mcp.c -o mcp.o
cc -O -DGORK_TUI -DGORK_NO_ACP -DGORK_NO_A2A \
   -DGORK_VERSION='"5.1B"' -c main.c -o main.o
cc -o gork main.o relay.o cJSON.o tui.o mcp.o -lcurses -lm
```

`-D'NAN=sqrt(-1.0)'` is needed: Compaq C rejects cJSON's
`#define NAN 0.0/0.0` fallback with `Error: ... compile-time evaluation
of the constant expression "(double)0.0/0.0" (constfoldns)`. Defining
`NAN` on the command line makes cJSON keep that definition (`cJSON.c`
has `#ifndef NAN`). `GORK_NO_ACP` and `GORK_NO_A2A` leave out `acp.c`
and `a2a.c`; compile `main.c` with the same defines as the rest.

## Test

On the system, build the fake API and run the batch checks:

```sh
cc -O -o fakeapi testing/fakeapi.c
sh testing/vmcheck.sh ./gork ./fakeapi
sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh
```

All checks pass, including MCP on stdio with the third argument. The TUI
runs on the serial console with `TERM=vt100`: the trust question, a
reply from the fake API, a `write_file` approval, and `/quit`.

## The ES40 emulator

ES40 was built headless on Linux (the Rust slirp backend needs cargo
1.89 or newer):

```sh
cmake -S . -B build -DES40_DISABLE_SDL=ON -DES40_DISABLE_X11=ON \
    -DES40_ENABLE_CFG_SDL=OFF -DES40_DISABLE_ASMJIT=ON
cmake --build build
```

The configuration used: `gui = null`; one `ev68cb`; 1 GB of memory; the
SRM ROM `cl67srmrom.exe` and the S3 VGA BIOS `86c764x1.bin`; the SRM
console on serial port 0 (`vga_console = false`; serial0 `raw_mode =
true`, listening on 127.0.0.1:21264, serial1 on 21265); a `sym53c810`
with the disk on disk0.0 and the CD on disk0.4; a `dec21143` NIC with
`type = "slirp"`.

The emulator waits for a client on each configured serial port before
the CPU starts. In this setup port 21264 is the console; a small socket
reader on 21265 can stand in for the second port. A socket that logs
the console output and writes input from a FIFO is enough to drive the
installer and the shell.

The install is the normal 5.1B CD install over the serial console:
`boot dka400` at the `P00>>>` prompt, U.S. English, All Software, All
kernel options, no LSM, the default UFS layout on disk0.0. It takes a
few hours under emulation; the system then reboots into the new kernel
and reaches a login prompt. The media used is `V5.1Br2650_O1.iso`
(Operating System), from archive.org's `v-5.1-br-2650-o-1` item (md5
122812314e8d601b72820f09805afd6d); the A1 and A2 (Associated Products)
discs and the patch kit were not needed.

The slirp network is 10.0.2.0/24 with its gateway at 10.0.2.2:

```sh
ifconfig tu0 10.0.2.15 netmask 255.255.255.0 up
route add default 10.0.2.2
```

The guest could ping 10.0.2.2, but services on the host had to be
reached at the host's own address through the emulator's NAT.

At root login Tru64 prints "Can't find an OSF-BASE, UNIX-WORKSTATION, or
UNIX-SERVER license PAK"; the compiler, the tests and the TUI above
worked anyway. Real hardware was not tried
([TODO-REAL.md](../TODO-REAL.md)).
