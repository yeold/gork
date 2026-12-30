# gork on the classic Mac OS

Experimental: it runs on System 7.5.3 in Basilisk II (Test, below), and
has not yet met a real Mac. Released since 1.6, as
`gork-<version>-mac68k.zip`.

gork for System 7 on a 68k Mac (a 68020 or better) is a program with a
console window, in batch mode or a TUI, on MacTCP (or Open Transport's
MacTCP).  There is no shell on a Mac, so no `run_command`, and no MCP, as
on DOS; the TUI is gork's own (`maccurses.c`), over the QuickDraw window.

## Run

`gork-<version>-mac68k.zip` has the program as MacBinary (`gork.bin`)
and on an HFS disk image (`gork.dsk`). Put `gork.cnf` beside the program:

```
relay = 192.168.1.10:8443
api_key = sk-ant-...
```

Start it, and type gork command lines at its prompt:

```
gork> "write hello.txt with a greeting in it"
gork> set "GORK_DIR=/Macintosh HD/Work"
gork> --version
gork> quit
```

`set NAME=value` and `unset NAME` set what gork would take from the
environment (`GORK_DIR`, `GORK_CONFIG`, ...); words are parted by spaces,
so quote one that has them. gork works in `GORK_DIR`,
or the program's folder. Type `gork` alone for the TUI: the trust prompt
first, then the chat pane (`Enter send | Up/Down history | PgUp/PgDn |
/new /compact /effort /mcp /quit`), with bold, dim and reverse cells on
the same Monaco 9 grid. The arrow, page, Home, End and forward-delete keys
work; Esc aborts a reply, `/quit` (or ^D on an empty line) returns to the
`gork>` prompt. Command-period interrupts; the close box and Command-Q
quit. The window is in Mac Roman, and gork in UTF-8: what gork
prints is shown in Mac Roman (a `?` where it has no such character), and
what is typed reaches gork as UTF-8.

A file `gork.in` beside the program is read in place of the keyboard,
and what the window shows goes to `gork.out` too. A line `shutdown` at
its end turns the Mac off: the tests run it so.

## Paths

gork writes paths as `/Volume/Folder/file`; the Mac's
`Volume:Folder:file` is the same place. A `/` in a Mac name is a `:` to
gork. Names are in Mac Roman on the Mac and in UTF-8 to gork, as text is
(below). `/` alone lists the volumes. Full paths stop at the File Manager's
255 characters. Files gork makes are SimpleText's (`TEXT`, `ttxt`).

A text file (`TEXT`) is in Mac Roman on the Mac, its lines ending in CR;
gork's text is UTF-8, its lines ending in LF. gork reads and writes a
text file in the one and sees it in the other, so SimpleText shows what
gork wrote and gork reads what SimpleText wrote. A file read and written
again is as it was, but what Mac Roman has no character for (most of
Unicode: emoji, Greek, Cyrillic, CJK) is written as `?`. Sizes are the
Mac's, in bytes of Mac Roman. Other files are read and written as they
are.

## The network

MacTCP, set up in its control panel (or the TCP/IP control panel of Open
Transport). Host names go through the resolver of that control panel;
give the relay's address if there is none. The relay does TLS, as
everywhere (README).

## Build

```sh
sh macbuild.sh [OUT] [WORK]
```

The first run builds [Retro68](https://github.com/autc04/Retro68), the
cross toolchain, for 68k into `WORK` from a pinned commit, with its
Multiversal Interfaces: about 40 minutes, and 9 GB while it builds; the
toolchain kept is about 450 MB. Later runs use it. `RETRO68=dir` uses a
Retro68 toolchain built already instead. Needs git, gcc and g++, make,
cmake, bison, flex, texinfo, ruby, the GMP, MPFR, MPC, Boost and zlib
headers (for Retro68), python3 and zip.

Jenkins builds it, tests it in Basilisk II when the agent has a Mac ROM
(see [MAINTAINING.md](../MAINTAINING.md), "Open questions"), and releases
it with the other packages.

## Test

```sh
python3 testing/mactest.py gork-<version>-mac68k.zip FAKEAPI ROM
```

FAKEAPI is `testing/fakeapi.c` built for this machine, ROM a Quadra 800's
(1 MB, checksum F1ACAD13), which is Apple's: bring your own. The test
fetches System 7.5.3 from the Internet Archive into `$GORK_VM/mactest`
(an installed volume, and Apple's CD for MacTCP), puts MacTCP set up and
gork with a `gork.in` in the Startup Items of that volume, and starts it in
Basilisk II on its slirp network, where the fake API is 10.0.2.2. gork
runs the script and turns the Mac off; its transcript and the files it
wrote are read off the volume with machfs. Eighteen checks, including the
TUI (the trust prompt, a reply in the pane, `/quit`); the script's `~` lines
are typed into the TUI, and the screen it showed is written to `gork.out`.
Needs BasiliskII (Debian's `basilisk2`, in contrib), Xvfb, and Python's
machfs and macresources.

QEMU's `q800` starts System 7 from the CD, but not from a disk: a SCSI disk
needs a driver on it, and Apple's tools will not put one on a disk they do
not know. Basilisk II starts from an HFS volume as it is.

## How it works

As for barebox and GRUB: gork's half is `main.c`, `relay.c`, `tui.c`,
cJSON, `fwlibc.c` and `barebox/libc.c`, built against `fwinclude/` (and
`mac/include/` for `stdint.h`) with every C library name made `gork_NAME`
(`barebox/rename.py`) and joined into one object (`barebox/gork.lds`).
`mac/glue.c`, built with Retro68's headers and C library, gives the calls
of `barebox/bb.h` on the File Manager, the clock and its console window
(`mac/console.c`, a QuickDraw window of Monaco 9), and those of `ip.h`
on MacTCP in place of gork's own TCP/IP.  `maccurses.c`, built on the
Mac's side over that window, is the curses subset the TUI calls: a cell
grid, styles, keys from the event queue (`mackeys.h`), and a screen dump
to `gork.out` when the TUI ends.
Before each command line it puts gork's variables back as they were at
the start, and comes back from `exit()` by `longjmp`. It moves the stack
limit down 512K first, as a 68k Mac gives a program about 24K of stack.
The program is about 190K: Retro68's own console window, in C++, would
bring most of libstdc++ with it, a megabyte.
