# <img src="images/gork.png" width="64" alt="gork logo"> gork -- C89 AI Coding Agent for Retro, Vintage & Classic Operating Systems

A lightweight terminal AI coding agent and LLM client for old, retro and
obscure operating systems -- from 1980s MS-DOS and classic Unix to modern
Linux, BSD, macOS and Windows.

gork is an AI agent for the machines everything else has left behind. Like
Claude Code or Cline in a terminal, it runs the usual agentic tool-use loop
-- send a task, get tool calls back, execute them locally, feed the results
in, repeat -- on vintage and modern systems from 1984 to today:
MS-DOS 2.11 and Windows 1.04, Linux 1.0, the first BSDs, Solaris 2.5.1,
SunOS 4, AIX, HP-UX, SVR4, NeXTSTEP, OS/2 Warp, BeOS, QNX, Plan 9,
Windows 95 and NT 3.1, Minix, GNU/Hurd, Haiku, classic Mac OS on 68k,
bare-metal UEFI and the barebox and GRUB boot loaders, and just
as well on a current Linux, macOS or Windows 11. One codebase for all of
them, with a batch CLI mode and a full-screen interactive curses TUI. The
[table below](#tested-systems) says what it has been run on.

It is small: about 9,700 lines of strict ANSI C89 in its six main files
(main.c, relay.c, tui.c, mcp.c, acp.c, a2a.c) and a binary of about 120 KB (x86-64 Linux,
`-O2`, dynamic, stripped), with no dependencies beyond libc, a curses
library (`ncurses`, System V `curses`, or `PDCurses`) and the vendored cJSON.
It builds with gcc 2.4.5, with a single compiler command where `configure`
cannot run, and asks the system for little: TCP sockets (or IPX/SPX on DOS
and Windows), a terminal, a file system. No TLS, no threads, no C99.

It talks to any server that speaks the Anthropic Messages API (`/v1/messages`)
or OpenAI Chat Completions (`/v1/chat/completions`) format: Claude on
Anthropic's API, OpenAI, or a local LLM behind Ollama, llama.cpp, vLLM or
LM Studio (see [Local models](#local-models)). It speaks plaintext HTTP/1.0;
reaching an HTTPS endpoint is the job of a [relay](#why-a-relay), unless
gork is built with OpenSSL.

The project page is <https://gork.yeold.org>: what it is, which systems it
runs on, and where to download it.

## Features at a glance

- **Strict ANSI C89 / ISO C90**: ~9,700 lines of portable C in the six main files (a few thousand more across the per-system ports), a ~120 KB stripped binary, no C99, no threads, no OpenSSL/TLS library required on the target machine.
- **Runs across four decades of hardware and OSes**: 16-bit real-mode MS-DOS (8086, 640 KB RAM) and 32-bit DOS (DJGPP), Windows 1.0 to 11 and NT 3.1+, early Linux (kernel 1.0, Slackware, Debian), FreeBSD/NetBSD/OpenBSD/DragonFly/MidnightBSD, commercial Unix (SunOS 4, Solaris, illumos, AIX, HP-UX, Tru64, SVR4), NeXTSTEP/OPENSTEP, OS/2 Warp, BeOS, Haiku, QNX, Minix 2 & 3, Plan 9 (9front and Fourth Edition), GNU/Hurd, macOS (PowerPC Panther to Apple silicon), classic Mac OS on 68k, bare-metal UEFI (`x86-64` and `arm64`, with its own built-in TCP/IP stack when firmware lacks one), and the barebox and GRUB boot loaders (as a command, on that stack).
- **Full agentic coding workflow**: local tools for reading, creating and editing files (`read_file`, `write_file`, `edit_file`), directory listing (`list_dir`), shell command execution (`run_command`), project rules (`GORK.md`), `SKILL.md` skills (compatible with Claude Code and Cline), and **Model Context Protocol (MCP)** servers over stdio and streamable HTTP.
- **Interactive curses TUI & batch CLI**: full-screen terminal chat interface with tool approval prompts, directory trust, context window tracking and auto-compaction (`/compact`), or scriptable one-shot batch mode.
- **Agent Client Protocol (ACP)**: `./gork --acp` makes gork the agent an editor drives over JSON-RPC 2.0 on stdin/stdout -- streamed text, tool-call cards and approval prompts in the editor's own chat pane, no terminal involved.
- **Agent2Agent (A2A)**: `./gork --a2a PORT` makes gork a remote agent other agents delegate to over HTTP -- an agent card for discovery, `message/send`, `message/stream` (Server-Sent Events), `tasks/get`, `tasks/cancel` and push-notification webhooks, behind a bearer token. [matrix-bridge/](matrix-bridge/) puts a Matrix room on top of it.
- **Anthropic, OpenAI & local LLMs**: native `/v1/messages` and `/v1/chat/completions` (`protocol = openai`) support for Claude, OpenAI, Ollama, llama.cpp, LM Studio and vLLM over TCP/IP or IPX/SPX.

## Contents

- [Features at a glance](#features-at-a-glance)
- [Tested systems](#tested-systems)
- [Packages](#packages)
- [Why a relay](#why-a-relay)
- [Build](#build)
- [Run](#run)
  - [Interactive TUI](#interactive)
  - [Editors: the Agent Client Protocol](#acp)
  - [Remote agents: the Agent2Agent protocol](#a2a)
  - [Local models (LM Studio, Ollama, llama.cpp, OpenAI)](#local-models)
  - [Without TCP/IP: IPX/SPX](#without-tcpip-spx)
  - [Without any network: a serial line](#serial)
  - [Config](#config)
  - [Rules (`GORK.md`)](#rules)
  - [Skills (`SKILL.md`)](#skills)
  - [MCP servers (Model Context Protocol)](#mcp-servers)
  - [Tools](#tools)
- [Known gaps](#known-gaps)
- [Working on gork](#working-on-gork)
- [Licence](#licence)

## Tested systems

One row per family: the oldest release gork is verified on, what else was
tried, and where it stops. "Works" means it builds and runs; nearly all were
checked with a tool-use round trip in batch mode and in the TUI, and
openSUSE, Alpine, Debian 2.2, FreeBSD 15.1, OpenBSD 7.9, OmniOS,
GNU/Hurd, DragonFly, MidnightBSD, NetBSD 11.0, macOS and Cygwin pass all
of `testing/looptest.py`.

| Family | Oldest that works | Also works | Does not work |
|---|---|---|---|
| Linux | Slackware 2.0.0 (1994: Linux 1.0.9, gcc 2.5.8, libc 4.5.26, ncurses 1.8.5) | Slackware 3.0, Debian 1.3, 2.1 and 2.2, SuSE 8.1, openSUSE Tumbleweed (gcc 16), Alpine 3.24 (musl), uClibc (static, gcc 15) | Slackware 1.01 (libc 4.4.1): no `realpath`, no `has_colors` |
| FreeBSD | 2.0 (1994, gcc 2.6.2) | 2.0.5, 15.1 | 1.0 and 1.1.5.1: no `realpath` in libc |
| NetBSD | 1.0 (1994, gcc 2.4.5), with ncurses 4.2 added | 10.1, 11.0; 11.0 on m68k (virt68k, in QEMU) | |
| OpenBSD | 2.0 (1996, gcc 2.7.2.1) | 7.9 | |
| DragonFly BSD | 6.4.2 (gcc 8.3) | | |
| MidnightBSD | 4.0.8 (clang 19) | | |
| SunOS 4 | 4.1.4 (1994) on SPARC, with gcc 2.95.3 and ncurses 5.9 built there, in QEMU | | 4.1.3 and older: untested |
| System V Release 4.0 | Dell Unix SVR4 Issue 2.2 (1992, AT&T's C compiler, system curses) on the 386, in 86Box | | ESIX 4.0.3 and AT&T's own 2.1: untested |
| Solaris | 2.5.1 (1996, gcc 2.7.2) | 2.6, 10 | 2.4: its kernel panics at boot in QEMU, so untested |
| illumos | OpenSolaris build 134 (2010, gcc 3.4.3) | OmniOS r151058, with the system curses or ncurses | |
| AIX | AIX PS/2 1.3 (1992, MetaWare High C), in 86Box, over loopback only | 4.3.3 on POWER (gcc 2.8.1), in QEMU's 40p | AIX 5L and later: untested |
| HP-UX | 10.20 (1996) on PA-RISC, cross-compiled with gcc 12.4, assembled and linked on HP-UX | 11i v1 (11.11) | 11i v2 and v3: untested |
| Tru64 UNIX | 5.1B (Rev 2650) on Alpha, in the ES40 emulator, with the system cc (Compaq C 6.5) and curses: batch mode, TUI and MCP on stdio | | 5.0 and older: untested |
| Minix | 2.0.4 (2001, ACK), with its own TCP/IP | 3.3.0 (clang 3.4) | |
| NeXTSTEP | NeXTSTEP 3.3 for Intel (1995), with ncurses 4.2, in 86Box, over loopback only | OPENSTEP 4.2 (NeXT cc 744.13, gcc 2.7.2.1) | The 68k machines: untested |
| OS/2 | Warp 3 Connect (1995), with EMX 0.9d (gcc 2.8.1) and PDCurses 3.4 | Warp 4.52 | eComStation, ArcaOS: untested |
| GNU/Hurd | Debian GNU/Hurd 2026-03 (gcc 15, glibc 2.42) | | |
| QNX | 6.2.1 Non-Commercial Edition (2003, gcc 2.95.3, its ncurses), in QEMU | | QNX 4: untested |
| Plan 9 | 9front 11952 (2026), through APE (`pcc`), in QEMU: batch mode and a TUI (ANSI escapes on the console; under `vt(1)` in rio) | Fourth Edition (2002), 386, through APE (`pcc`), installed from the 9p.io CD in QEMU: batch mode and a TUI | Real hardware: untested; rio and drawterm: untested |
| Haiku | R1/beta6 | | Older releases: may work, untested |
| BeOS | R5 (2000; the free Personal Edition, gcc 2.9 from the 5.0.1 developer tools), with ncurses 5.9 built there, in QEMU | | BONE, 5.0.3: untested |
| macOS | Mac OS X 10.4 Tiger on PowerPC (2005, gcc 4.0 from Xcode 2.0, system ncurses 5.4), in QEMU; 10.3 Panther on PowerPC (gcc 3.3 from Xcode Tools 1.5, system ncurses), in QEMU | 26.6 on arm64 (Apple clang 21); 15 on Intel, where GitHub Actions builds the universal package and runs the suite | 10.0 to 10.2 and Mac OS X Server 1.0 (Rhapsody): untested |
| Windows (native, experimental; the `win32-legacy` package) | Windows NT 3.1 (1993), with `gorknt3.exe` from the same package; `gork.exe` from NT 3.51 and the first Windows 95 (both 1995), each with `msvcrt.dll` added. Built with MinGW, PDCurses and Winsock 1.1 | Windows 95 OSR2, NT 4.0, 98 SE, Me, 2000, XP SP3, 11, Server 2025; Wine 10 | |
| Windows (Cygwin; the `win32` package) | Cygwin 3.6 on Windows Server 2025 (gcc 14, ncurses 6.5) | | 64-bit Windows 10 and later only. The unpacked package is tested on GitHub's Windows runner with no Cygwin on `PATH`: the suite, and the TUI in a console |
| DOS, 32-bit (experimental; the `dos` package) | MS-DOS 3.30 (1988), with DJGPP, PDCurses and Watt-32, 386 or better | MS-DOS 4.01 and 6.22, DR-DOS 7.03, FreeDOS 1.3; in a DOS box under Windows 1.04 (1987, on MS-DOS 3.30), 2.03 and 2.11 (on MS-DOS 4.01), 3.0 and 3.1 (386 enhanced mode) | MS-DOS 2 and Windows/386 2.11: use the 16-bit build (DJGPP needs DOS 3) |
| UEFI (experimental; the `uefi` package) | UEFI 2.70 on x86-64, no operating system: `gorkx64.efi` from the UEFI shell, on the firmware's TCP/IP; EDK2's OVMF 2025.02, in QEMU. Batch mode and a TUI on the firmware's text console | arm64 (`gorkaa64.efi`), on EDK2's AAVMF in QEMU; U-Boot 2025.01 (arm64, in QEMU) and firmware with no TCP/IP of its own, on gork's own | Real PC firmware: untested |
| barebox (experimental; the `barebox-arm64` package) | barebox 2026.09 on arm64, as a `gork` command built in, on gork's own TCP/IP: QEMU's `virt` machine. Batch mode only | | Real boards: untested |
| GRUB (experimental; the `grub-x64`, `grub-aa64`, `grub-i386` and `grub-of` packages) | GRUB 2.14 as a `gork` command (a module), on gork's own TCP/IP, files written in RAM: x86-64 and arm64 UEFI (OVMF and AAVMF 2025.02, in QEMU), a BIOS PC over PXE (`grub-i386`: `gork.pxe`, fetched by the card's own ROM, with QEMU's TFTP server and an RTL8139), and PowerPC Open Firmware (`grub-of`: `gork-of.elf`, 32-bit big-endian IEEE 1275, fetched over TFTP under SLOF in QEMU's `pseries` machine, on `ofnet`). Batch mode only; a tool-use round trip on each | | Real hardware and distributions' own GRUBs: untested. A BIOS PC booted from disk has no card, since the PXE ROM is what provides one |
| Classic Mac OS, 68k (experimental; the `mac68k` package) | System 7.5.3 (1994) on a 68020 or better, in Basilisk II: batch mode and a TUI on a QuickDraw console window, MacTCP for the network. No `run_command` and no MCP (there is no shell and no curses library) | | A real Mac: untested. System 6, and MacTCP on a 68000 (a Mac Plus or SE): untested |
| KolibriOS (experimental; the `kolibrios` package) | The 2026 nightly LiveCD, in QEMU with an RTL8139: a tool_use round trip reading a file off the guest's own disk, in batch mode and in a TUI in a `console.obj` window. A [relay](#why-a-relay) is required (no TLS here). No `run_command` and no MCP (there is no shell) | | Real hardware: untested |
| DOS, 16-bit (experimental; the `dos16` package) | MS-DOS 2.11 (1984, Compaq's), real mode, built with Open Watcom for the 8086 | MS-DOS 3.30, 6.22, DR-DOS 7.03, FreeDOS 1.3; in a DOS box under Windows 1.04, 2.11/386, 3.0 and 3.1, also in standard mode | An emulated 8086 and 286 (DOSBox-X), no real one. Small limits (below) |

Beyond x86, Linux on s390x (big-endian), armhf, arm64, ppc64el, riscv64
and i386 passes the whole suite: cross-built with Debian 13's toolchains
and run under QEMU's user-mode emulation. So do the 32-bit big-endian
m68k, powerpc and hppa, cross-built with Debian unstable's (gcc 16).
On m68k it also builds natively and passes the whole suite on a whole
emulated machine, Debian unstable on QEMU's Quadra 800. OpenBSD 7.9 on SPARC64 (64-bit
big-endian, gcc 4.2.1) builds and passes the twelve checks that need no
pseudo-terminal; the TUI could not be run there.

Everything but SuSE 8.1, Haiku, NetBSD 10.1, openSUSE and Windows 11 ran
in QEMU or, for Debian 2.1 and 2.2, in Docker; macOS and Cygwin run on
GitHub Actions (`.github/workflows/build.yml`), the whole suite, the TUI
checks included. The oldest Linux and BSD systems are compiled by hand.
[docs/BUILD.md](docs/BUILD.md) has the instructions for every system
here, [docs/TODO-OSES.md](docs/TODO-OSES.md) the ones still to try, and
[docs/TODO-REAL.md](docs/TODO-REAL.md) the ones that have only met an
emulator and want a run on real hardware. The test machines behind the
DOS, Windows, Unix and other emulator rows can be rebuilt from
[testing/vm/](testing/vm/) ([docs/TODO-VMS.md](docs/TODO-VMS.md)). ZealOS, the TempleOS fork with
a TCP/IP stack, is not a gork build: a small HolyC client in
[zealos/](zealos/) speaks the same Messages API and runs the same
`read_file`, `write_file` and `list_dir` tools
([docs/build/zealos.md](docs/build/zealos.md)).

## Packages

Releases carry ready-made packages: a `.deb` and an `.rpm`, static Linux
binaries for ten CPUs (`gork-<version>-linux-<arch>.tar.gz`: amd64, i386,
arm64, armhf, riscv64, s390x, ppc64el, powerpc, m68k, hppa), static
binaries for FreeBSD 15.1, NetBSD 11.0 and OpenBSD 7.9 on amd64 and arm64
(`gork-<version>-<os>-<arch>.tar.gz`; the OpenBSD ones only for that
release), a macOS installer, `gork-<version>-uefi.zip` with `gorkx64.efi`
and `gorkaa64.efi` for the UEFI shell ([docs/build/uefi.md](docs/build/uefi.md)),
`gork-<version>-barebox-arm64.zip`, barebox for QEMU's arm64 `virt` machine
with gork in it ([docs/build/barebox.md](docs/build/barebox.md)),
`gork-<version>-grub-x64.zip` and `-grub-aa64.zip`, GRUB for x86-64 and
arm64 UEFI with gork in it and the module alone ([docs/build/grub.md](docs/build/grub.md)),
`gork-<version>-grub-i386.zip`, GRUB for a BIOS PC with `gork.pxe` for its
PXE ROM, `gork-<version>-grub-of.zip`, GRUB for PowerPC Open Firmware with
`gork-of.elf`, and the DOS and Windows zips below.
The DOS, legacy Windows and UEFI zips also come as `-nonet`
(`gork-<version>-dos-nonet.zip` and so on): no network at all, only a
[serial line](#serial).
Everything else builds from the source tarball.

There are two DOS packages, both without MCP servers, streaming or input
of several lines.
`gork-<version>-dos.zip` needs a 386 and is otherwise the full program. `gork-<version>-dos16.zip` runs in real mode, in 640K,
on anything down to an 8086, and where no protected mode is to be had
(Windows/386 2.x); there a conversation is kept to about 8000 tokens,
compacted from 4000, and a tool returns at most 8K at a time.

There are two Windows packages:

| Package | For | MCP servers | Commands run by |
|---|---|---|---|
| `gork-<version>-win32.zip` | 64-bit Windows 10 and later. The Cygwin build, with the Cygwin DLLs it needs; start `gork.cmd` | yes | a POSIX shell, `bin\sh.exe` in the package |
| `gork-<version>-win32-legacy.zip` | Windows 95 and NT 3.51 up to Windows 11: one small 32-bit `gork.exe`. `gorknt3.exe` beside it is the same for NT 3.1 and 3.5 | **no** (see [MCP servers](#mcp-servers)) | `cmd.exe` (`COMMAND.COM` on Windows 9x) |

The TUI is in every package built for a system with curses or a console
screen of its own; the barebox and GRUB command builds and the UEFI
`-nonet` serial package are batch mode. MCP, ACP and A2A need `fork`: the
Linux, macOS and Cygwin packages have all three, the BSD packages all but ACP,
and the DOS, `win32-legacy`, `mac68k`, KolibriOS and firmware packages none
of them.

## Why a relay

Modern TLS is not reachable from the machines gork is for: no usable OpenSSL,
no ciphers the API will accept, and nothing worth the effort of backporting.
So gork doesn't try. It POSTs plaintext to a relay host on your network, and
the relay terminates TLS on its behalf.

```
  old box                      modern box                  API server
+-----------+              +----------------+            +-------------+
|   gork   |- plaintext ->|  socat/stunnel |--- TLS --->| /v1/messages|
+-----------+   HTTP/1.0   +----------------+            +-------------+
```

**The relay sees everything in the clear, including your API key.** Run it on
a host and network you trust; it is the security boundary this design trades
away. That is the deal gork makes to run at all on hardware this old.

Where OpenSSL does work, a build made `./configure --with-openssl` (with the
`--enable-*` flags you want) does TLS itself, and needs no relay: leave
`relay` out and it connects to `host`, port 443, checking the certificate
against the system's trusted ones (or `SSL_CERT_FILE`). An `https://` MCP
server is reached the same way. For a server with a self-signed certificate, `ca_file` names that
certificate (PEM) and gork trusts it too; `tls_verify = no` takes any
certificate unchecked, which lets anyone in between read the API key.

HTTP/1.0 with `Connection: close` is deliberate: the server then replies
unchunked and closes the socket, so "read until EOF" is complete and correct
framing. A server that sends a chunked reply all the same is understood.

## Build

gork uses autotools. From a release tarball, or any tree that already has
`./configure`:

```sh
./configure --enable-tui --enable-mcp --enable-acp
make
```

From a git checkout, generate `configure` first (needs autoconf and
automake):

```sh
autoreconf -i
./configure --enable-tui --enable-mcp --enable-acp
make
```

The TUI, MCP and ACP are opt-in: `./configure` on its own builds the
batch-only binary, which answers `this build has no TUI` unless a task is
given on the command line. Add `--enable-a2a` for the A2A server. Each
feature is independent; a build without MCP has no `/mcp` command and one
without ACP does not take `--acp`.

Produces `./gork`; `make install` puts it in `/usr/local/bin` (change with
`./configure --prefix=...`). cJSON is vendored in [cJSON/](cJSON/); the only
link dependencies are curses and `-lm`. On a UTF-8 terminal, configure with
`./configure --enable-tui --enable-mcp --enable-acp LIBS=-lncursesw` so
non-ASCII text renders.

[docs/BUILD.md](docs/BUILD.md) has the instructions for each operating
system: packages to install, flags, the one-line compiler command for
systems too old to run `configure`, and what to do without curses headers.

## Run

Start a relay on a machine that can do TLS:

```sh
socat TCP-LISTEN:8443,fork,reuseaddr OPENSSL:api.anthropic.com:443
```

or [gork-relay](https://github.com/yeold/gork-relay), which does the same
(`gork-relay api.anthropic.com`) and can also be reached
[without TCP/IP](#without-tcpip-spx), or, if you'd rather have a
long-lived service, stunnel in client mode:

```ini
[anthropic]
client  = yes
accept  = 0.0.0.0:8443
connect = api.anthropic.com:443
```

Then point gork at it in `~/.gork.conf` (`gork.cnf` on DOS and Windows:
see [Config](#config)):

```ini
relay   = relayhost:8443
api_key = sk-ant-...
```

and run a task:

```sh
./gork "what's in main.c?"
```

Agent text goes to stdout; tool calls and diagnostics go to stderr, so
`./gork ... 2>/dev/null` gives you just the answer.
`./gork --version` prints the version and exits, `./gork --help` the
options (the settings with their defaults and variables).

<a id="interactive"></a>
### Interactive TUI (Terminal User Interface)

Leave off the task to get a chat TUI, Cline-style:

```sh
./gork
```

The first time you start the TUI in a directory, gork asks whether to trust
it -- before reading anything from it, since `GORK.md` (or `AGENTS.md`) and
`.gork/skills` become instructions to the model:

```
Trust this directory?
  y  yes
  e  yes, and let gork edit files here without asking
  n  no, quit
```

The answer is remembered in `~/.gork/trusted` (`trust <dir>` or
`edits <dir>` lines; edit or delete them to change your mind), and covers
subdirectories too. With `e`, `write_file` and `edit_file` run without a
prompt; commands and MCP tools still ask. Starting in your home directory or
`/` gets an extra warning. Batch mode never asks: naming a task on the
command line is consent enough.

Each message continues the same conversation. Before any `write_file`,
`edit_file` or `run_command`, gork shows what it is about to do and asks: `y` allow, `n`
decline (the model is told and adapts), `a` allow that tool for the rest of
the session. Reads never ask.

Keys: Enter send, `\` then Enter a new line (neither on DOS), and a block pasted
in stays one message, its lines kept: Enter sends the lot once the paste is in.
Left/Right/Home/End/Delete
edit, Up/Down earlier lines, PgUp/PgDn scroll, Ctrl-U clear the line, Esc abort the running task, Ctrl-D (on an empty line) or `/quit` exit. `/new` clears the conversation. A task
that fails (network, API error) is dropped from the conversation so the next
message starts clean; an aborted one is kept, so you can redirect it.

Esc stops waiting for the model at once, and at an approval prompt it
declines and stops. A running command is interrupted; an MCP call that is
already running finishes first.

The status bar shows how full the context is (`ctx 42k/200k (21%)`), from
the token counts the server reports with each reply. `/compact` replaces the
conversation with the model's own summary of it. gork also does this by
itself, in batch mode too, once the context passes `auto_compact` percent of
`context_window` -- between turns, even in the middle of a task.

`/effort high` sets the reasoning effort for the following requests (`low`,
`medium`, `high`, `xhigh`, `max`, or `default` to send none); `/effort` alone
shows it, and so does the status bar. It starts at `default_effort`.

`/save [path]` writes the conversation to `.gork/session.json` (`_gork/session.jsn`
on Windows) or the given file; `/load [path]` (or `/resume [path]`) restores it.

`/mcp` lists the MCP servers with their index, transport, protocol, tool count
and whether they are running; `/mcp stop N` stops server N. `/mcp restart N` is
not wired up yet -- it says to restart gork.

<a id="acp"></a>
### Editors: the Agent Client Protocol

With `--acp` gork is not a terminal program at all: it speaks the
[Agent Client Protocol](https://agentclientprotocol.com/protocol/v1/) on
stdin and stdout, and any ACP client -- Zed, for one -- draws the chat pane,
the streamed answer and a card per tool call, and asks its own way whether a
tool may run.

```sh
./gork --acp
```

stdout is the protocol and nothing else; the answer also goes to stderr, so a
human running it by hand still sees what gork is doing. `session/new`'s `cwd`
is the directory the file tools are confined to, so the editor decides what
gork may touch, and `allow always` there is remembered exactly as the TUI's
`a` is. A `session/cancel` from the client stops the reply in flight.

Not in the DOS, native-Windows or firmware builds: those have no `fork`, and
ACP needs one. The checks are `testing/fakeacp.py`.

<a id="a2a"></a>
### Remote agents: the Agent2Agent protocol

With `--a2a PORT` gork is a server another agent delegates to, over the
[Agent2Agent protocol](https://a2a-protocol.org/latest/specification/)
(JSON-RPC 2.0 over HTTP, A2A version 1.0):

```sh
./gork --a2a 8445
```

`GET /.well-known/agent-card.json` is the card a client reads first, and it
needs no token. The rest does, if `a2a_token` is set in the config (or
`A2A_TOKEN` in the environment): `Authorization: Bearer <token>`, or a 401.
With no token set none is asked for, so put it only on a network you trust.

A task is one conversation: `message/send` with text parts starts it and
returns the task, and the client polls `tasks/get` for the answer, or
subscribes with `message/stream` and gets `working` and `completed` events as
Server-Sent Events, the artifact last. `tasks/cancel` stops one. A client that
would rather be called back registers a webhook with
`tasks/pushNotificationConfig/set`, and gork POSTs the task's status and
artifact to it, with the secret it was given.

A task runs the batch-mode tools in gork's working directory (`allow` applies
as usual), and there is no channel to ask anyone anything: a tool call that
would prompt -- a write, an edit, an MCP call -- is declined and the model is
told so. `--a2a --trust PORT` approves those instead; reads run either way.
`run_command` stays off unless `GORK_ALLOW_RUN` is set, trust or not. So run it
as a user that may touch only what you mean to expose. It needs a `relay` -- a
task makes API calls -- and `--a2a` exits without one.

The packages for Unix, macOS and Cygwin have it; the DOS, legacy-Windows,
KolibriOS and firmware builds cannot, since A2A needs `fork`.

[matrix-bridge/](matrix-bridge/README.md) is a Python bot that puts a Matrix
room on top of this endpoint, one task per room conversation.

<a id="local-models"></a>
### Local models (LM Studio, Ollama, llama.cpp, vLLM & OpenAI)

LM Studio 0.4.1+ serves a native Anthropic-compatible `/v1/messages`, which is
the same wire format gork already speaks -- so a local model needs **no
adapter and no relay**. It's plaintext HTTP on localhost; the relay only ever
existed to terminate TLS.

Start the LM Studio server, load a model, then use a config like:

```ini
relay = localhost:1234
host  = localhost:1234
model = ibm/granite-4-micro
```

No `api_key` needed -- gork only insists on one when the target is actually
`anthropic.com`. If you've turned on *Require Authentication* in LM Studio,
set `api_key` to the token it gives you; it rides the same `x-api-key` header.

`model` must name a model LM Studio has loaded (`curl
localhost:1234/v1/models` lists them) -- the default `claude-opus-5` means
nothing locally.

The same applies to any other server exposing an Anthropic-compatible
`/v1/messages`.

Local servers are sometimes loose about server-sent events.  gork takes a
stream that ends at `message_stop` without the `message_delta` stop reason,
accepts a last event with no trailing newline, uses the SSE `event:` name
when the JSON has no `type`, keeps a tool call whose input is already
complete in `content_block_start`, and finishes a block whose stop event
never came.  If a server's stream has no end marker at all (`message_stop`
or stop reason; for OpenAI `finish_reason` or `[DONE]`), gork still
reports "the reply stopped before its end"; `stream = no` turns streaming
off for that server.

For a server that only speaks the **OpenAI** chat completions format
(llama.cpp, Ollama, vLLM, OpenAI itself and the many services shaped like
it), add `protocol = openai`. It is confirmed working, tool calls
included, with GLM-5.3-Flash; it has not been tried from the DOS build.

```ini
relay    = localhost:11434
host     = localhost:11434
protocol = openai
model    = qwen3
```

gork then posts to `/v1/chat/completions` (change it with `path`) and sends
`api_key`, if there is one, as `Authorization: Bearer`. The key's
environment override becomes `OPENAI_API_KEY`, so that an exported
Anthropic key is never sent to another service. Everything else works the
same: tools, skills, MCP servers and compacting. What differs:

- No token limit is sent; the server's default applies.
- An assistant turn with no text and no tool call (the model said nothing)
  is left out of the request; vLLM rejects such a turn with HTTP 400
  "Invalid assistant message".  vLLM's top-level error JSON is printed as
  `gork: BadRequestError: ...` rather than raw JSON.
- Effort goes out as `reasoning_effort`, with the same five names. Servers
  that know fewer levels may refuse `xhigh` or `max`.
- Reasoning text a server returns beside the answer is dropped.
- `path` is the whole request path, not a base URL: where another client
  is given `https://server/v1` and adds `/chat/completions` itself, gork
  takes `path = /v1/chat/completions`, which is the default. `path = /v1`
  gets a 404.
- A hosted service is HTTPS, so it needs a relay that forwards to it, as
  for Anthropic. The relay passes `Host` on as gork wrote it, so `host`
  must name that service, not the relay; left out, it is
  `api.anthropic.com`, and the service most likely answers 404.
- Requests carry `User-Agent: gork <version>` and the same in `X-Title`, so
  OpenRouter and its like can tell gork from another client.

<a id="without-tcpip-spx"></a>
### Without TCP/IP: IPX/SPX

On an IPX network without TCP/IP, the DOS and Windows builds can reach a
[gork-relay](https://github.com/yeold/gork-relay) over SPX. The relay
prints its address when started with `-x`; give it to gork, in hex:

```ini
relay = spx:0.525400A1B2C3:8443
```

DOS, either build, needs an IPX driver with SPX loaded (`IPXODI`,
`IPX.COM`, or `PDIPX` on a packet driver); Windows 95 to XP need the IPX/SPX-compatible
protocol installed. Tested with PDIPX, IPXODI and a WSGEN-made `IPX.COM` on
FreeDOS, and on Windows Me. The
Unix builds have no SPX.

<a id="serial"></a>
### Without any network: a serial line

A Unix build made `./configure --with-serial --enable-tui --enable-mcp`,
and the `-nonet` DOS, Windows and UEFI packages, send everything over a
`gork-relay -S` at the other end of a null-modem cable:

```ini
relay = serial:/dev/ttyS0:38400
relay = serial:COM1:38400
```

[docs/SERIAL.md](docs/SERIAL.md) has the setup and the protocol.

### Config

gork reads `~/.gork.conf`, or the file `GORK_CONFIG` names. One
`key = value` per line; lines starting with `#` are comments. An unknown key
or a malformed line stops gork with the line number rather than being
skipped. Sample files are in [docs/examples](docs/examples/).

The DOS, Windows, UEFI, barebox and GRUB builds use other names, as a name with a
leading dot is awkward or impossible to create there. Wherever this README
says `~/.gork.conf`, `~/.gork` or `.gork`, read:

| | Unix | DOS and UEFI | Windows |
|---|---|---|---|
| Config file | `~/.gork.conf` | `gork.cnf` beside `gork.exe` (`gork.efi`) | `%USERPROFILE%\gork.cnf` (Windows 9x: beside `gork.exe`) |
| gork's directory (`trusted`, `skills`) | `~/.gork` | `_gork` beside `gork.exe` (`gork.efi`) | `%USERPROFILE%\_gork` (Windows 9x: beside `gork.exe`) |
| Project skills, in the working directory | `.gork/skills` | `_gork\skills` | `_gork\skills` |

On barebox they are `gork.cnf` and `_gork` in `/env` (or `$HOME`), on GRUB
in `$prefix`, beside `grub.cfg` (or `$HOME`).

If `HOME` is set, DOS, UEFI and Windows look there instead (it is, for
one, in Git Bash; on UEFI it is a shell variable). gork's own messages name
the full path of the file it means. None of these builds checks who can
read the config file, and none has MCP servers, so there is no `mcp.json`.

| Key | Env override | Default | Meaning |
|---|---|---|---|
| `relay` | -- | *(required, but for a build `--with-openssl`)* | `host:port` gork connects to: the relay, or a local server. Or `spx:NET.NODE:SOCKET`, a gork-relay on an IPX network: see [Without TCP/IP](#without-tcpip-spx). Or `serial:DEVICE[:BAUD[:rtscts]]` in a build `--with-serial` or a `-nonet` package: see [a serial line](#serial). In a build `--with-openssl`, `tls:host:port` does TLS to that server, and with no `relay` at all gork does TLS to `host` |
| `api_key` | `ANTHROPIC_API_KEY` (`OPENAI_API_KEY` with `protocol = openai`) | *(required for anthropic.com and openai.com)* | Sent as the `x-api-key` header, or as `Authorization: Bearer` with `protocol = openai` |
| `protocol` | `AGENT_PROTOCOL` | `anthropic` | Wire format: `anthropic` (Messages API) or `openai` (chat completions); see [Local models](#local-models) |
| `model` | `AGENT_MODEL` | `claude-opus-5` | Model id |
| `host` | `AGENT_HOST` | `api.anthropic.com` | `Host:` header value |
| `path` | `AGENT_PATH` | `/v1/messages`, or `/v1/chat/completions` with `protocol = openai` | Request path |
| `allow` | -- | *(none)* | Extra directories the file tools may read and write, `:`-separated (`;` on DOS and Windows; up to 8) |
| `max_turns` | `AGENT_MAX_TURNS` | `24` | Tool round-trips per task before gork gives up |
| `retries` | `AGENT_RETRIES` | `2` | Extra attempts for a request that hits a network error, 429 or 5xx (0..10) |
| `context_window` | `AGENT_CONTEXT_WINDOW` | `200000` | Tokens the model can take; set it to the loaded context length for a local model |
| `auto_compact` | `AGENT_AUTO_COMPACT` | `80` | Compact once the context passes this percentage of `context_window` (0 = never, max 99) |
| `stream` | `AGENT_STREAM` | `auto` | Whether the reply is asked for as a stream and shown as it arrives: `yes`, `no`, or `auto`, which is yes in the TUI and no in batch mode. A server that answers whole all the same is fine. Not on DOS |
| `timeout` | `AGENT_TIMEOUT` | `120` | Seconds one API request, MCP tool call or `run_command` may take before it fails |
| `default_effort` | `AGENT_DEFAULT_EFFORT` | *(unset: model default)* | Reasoning effort at startup: `low`, `medium`, `high`, `xhigh` or `max`, sent as `output_config.effort` (`reasoning_effort` with `protocol = openai`); `/effort` changes it in the TUI |
| `ca_file` | `AGENT_CA_FILE` | *(none)* | Build `--with-openssl`: a PEM file of certificates trusted beside the system's, for a server with a self-signed certificate. Covers the API and `https://` MCP servers |
| `tls_verify` | `AGENT_TLS_VERIFY` | `yes` | Build `--with-openssl`: `no` takes any certificate, unchecked, for the API and MCP servers alike |
| `a2a_token` | `A2A_TOKEN` | *(none: no auth)* | Bearer token an A2A client must send (see [Remote agents](#a2a)) |

A set environment variable beats the file, and gork says so at startup (e.g. `model meta/muse-glimmer from AGENT_MODEL overrides ~/.gork.conf`), since a stale `export` in an old shell is easy to forget. If the file holds `api_key` and
anyone but you can read it, gork refuses to start: `chmod 600 ~/.gork.conf`.
(Not on DOS, UEFI and Windows, the Cygwin build included: there are no
such modes there.)

Two more switches are environment-only:

| Variable | Meaning |
|---|---|
| `GORK_TRACE` | Dump response headers and bodies to stderr |
| `GORK_ALLOW_RUN` | Offer `run_command` in batch mode (see [Tools](#tools)) |

### Rules

If `GORK.md` exists in the working directory, its contents are sent as the
system prompt on every request; without one, `AGENTS.md` is read instead. Rules for every project go in
`~/.gork/GORK.md` (`_gork` on DOS and Windows: see [Config](#config)),
which comes first, before the project's. A missing file is fine; an
unreadable or oversized (>64 KiB) one stops gork rather than running
without your rules.

### Skills

A skill is a directory holding a `SKILL.md` -- the same layout Claude Code
and Cline use, so their skills drop straight in:

```markdown
---
name: release
description: >
  Cut a release: bump the version, tag, and build the tarball.
  Use when asked to release or ship.
---
Steps the model should follow...
```

gork loads skills from `.gork/skills/<name>/` in the working directory and
from `~/.gork/skills/<name>/` (`_gork` on DOS and Windows: see
[Config](#config)); a project skill wins over a user skill of the
same name. Only each skill's name and description go into the system prompt
(after the rules); the model calls the `skill` tool to load the full
instructions when a task matches. A skill without a description is skipped
with a warning.

The frontmatter parser understands one-line values and `>` / `|` blocks,
which is what skills use in practice -- not YAML in general.

<a id="mcp-servers"></a>
### MCP servers (Model Context Protocol)

gork is an MCP client for **stdio** servers, local programs it starts and
talks to over their stdin/stdout, and for **streamable HTTP** servers. List
them in `~/.gork/mcp.json`, in the
same `mcpServers` shape Claude Code and Cline use (Zed's, with a
`"transport"`, is read too), so existing entries can be
copied over:

```json
{
  "mcpServers": {
    "notes": {
      "command": "python3",
      "args": ["/opt/mcp/notes_server.py"],
      "env": { "NOTES_DIR": "/home/me/notes" },
      "autoApprove": ["search"]
    }
  }
}
```

**Not in every build.** Starting a server needs `fork`, so MCP is there
only where the system has it:

| Build | MCP servers |
|---|---|
| Unix, from source or from a package: the `.deb`, the `.rpm`, the Linux binaries, macOS | yes |
| Windows, `win32` package (Cygwin) | yes |
| Windows, `win32-legacy` package (`gork.exe`, `gorknt3.exe`): Windows NT 3.1 to XP, 95 to Me | **no** |
| DOS, `dos` and `dos16` packages | **no** |

The builds without it ignore `mcp.json` and say nothing.

At startup gork runs each server, asks for its tools, and offers them to the
model as `mcp__<server>__<tool>`. In the TUI every MCP call asks for approval
first, unless the tool is in that server's `autoApprove` list or you've
answered `a`. `"disabled": true` skips a server. `"tools": [...]` offers
only the named tools -- every tool's schema goes out with every request, and
some servers list enough to overflow the model's context on their own.

A server that fails to start or doesn't answer within 30 s is reported and
skipped; the others still load. A call that takes longer than `timeout`
(120 s) fails with an error the model sees, and output past 64 KiB is cut
off. Server stderr is discarded unless
`GORK_TRACE` is set, so its logging doesn't flood the TUI.

An HTTP server has a `"url"` instead of a `"command"`, and may have
`"headers"` (a token, say). Unless built `--with-openssl`, gork has no
TLS: an `https://` server is reached through a relay that has, named by
`"relay"`, as the API is:

```json
"web":  { "url": "http://127.0.0.1:10530/mcp" },
"docs": { "url": "https://mcp.example.com/mcp", "relay": "localhost:8444",
          "headers": { "Authorization": "Bearer ..." } }
```

`"headers"` sends any header as given; `"auth": { "type": "bearer",
"token": "..." }` is shorthand for the `Authorization: Bearer` one. Both apply
to HTTP servers only.

Tools are the main thing gork asks a server for. Each server whose
`initialize` result advertises `resources` gets a `mcp__<server>__resources`
tool, and one that advertises `prompts` gets `mcp__<server>__prompts`: with no
arguments the first calls `resources/list` (every page) and prints the
resources' URIs, names, MIME types and descriptions, and with `{"uri": ...}` it
calls `resources/read` and returns the text (a binary `blob` is named, not
dumped). The prompts tool lists `prompts/list` when called without a name, and
with `{"name": ..., "arguments": {...}}` it calls `prompts/get` and returns the
prompt's messages. Both tools go through the usual approval, like any MCP
call, and their output is capped at 64 KiB like a tool's.

The client also declares the `resources`, `prompts` and `sampling`
capabilities in `initialize`, and answers those requests when a server makes
one. MCP defines resources and prompts as *server* features -- a client asks
for them; nothing in the spec has a server ask a client -- so what gork answers
here is its own extension, from what it already holds: `resources/list` is the
entries of the working directory, `resources/read` returns one of them through
the same confinement the file tools use, `prompts/list` is the two built-ins
(`gork.code_review` and `gork.summarize`) plus every skill as
`gork.skill.<name>`, whose text is that skill's `SKILL.md`, and
`sampling/createMessage` -- the one direction the spec does define -- runs the
server's messages through gork's own model and returns the reply, which is a
real API call at the user's expense. Non-text tool output (images, audio) is
replaced by a note.

### Tools

| Tool | Default | What |
|---|---|---|
| `list_dir` | on | List a directory, optionally recursive (sizes, `/` dirs, `@` symlinks) |
| `read_file` | on | Read a file (up to 64 KiB) |
| `write_file` | on | Create or overwrite a file |
| `edit_file` | on | Replace one exact snippet; refused if it matches zero or several times |
| `run_command` | batch: **off**, TUI: on | Run a `/bin/sh` command; returns stdout+stderr and `[exit N]` |
| `skill` | on when skills exist | Load a skill's `SKILL.md` |
| `mcp__<server>__<tool>` | from `~/.gork/mcp.json` | Tools from MCP servers (see [MCP servers](#mcp-servers)) |

The file tools are confined to the working directory plus any `allow`
directories from the config: paths are resolved through symlinks and `..`,
and anything landing outside is refused. An `allow` directory that doesn't
exist stops gork at startup, and the model is told which extra directories
it has. `list_dir` never follows symlinks and doesn't descend into hidden
directories, and stops at 8 levels deep or 2000 entries. `read_file` may also read inside
`~/.gork/skills`, so a skill's
extra files are reachable; nothing can write there.

```ini
allow = /home/me/projects:/srv/data
```

`write_file` and `edit_file` save through a temp file and a rename, so a
failed write never leaves a half-written file, and an existing file keeps its
permissions. `edit_file` works on files up to 1 MiB; `read_file` returns up
to 64 KiB.

`run_command` cannot be confined -- the shell reaches whatever your user can --
so in batch mode it is only offered when `GORK_ALLOW_RUN` is set. The TUI
always offers it, because it asks before every command. Its stdin is
`/dev/null`, so a command that reads stdin fails instead of hanging; one that
prompts on `/dev/tty` (ssh, ftp, sudo passwords) still reaches you, since the
TUI hands the terminal back while the command runs. Output is capped at
64 KiB, and a nonzero exit is flagged as an error to the model.

A command that runs past `timeout` is killed, along with everything it
started (it runs in its own process group). Esc in the TUI, or Ctrl-C in
batch mode, interrupts the command and aborts the task. While a command runs,
Esc is the terminal's interrupt key, so arrow keys typed at a prompt
interrupt it too.

## Known gaps

- **A2A has no per-call approval.** A task declines any tool call that would
  ask unless the server was started with `--a2a --trust`; there is no
  `input-required` round trip for a client to answer one, so the choice is per
  server, not per call.
- **MCP's server-to-client resources and prompts are gork's extension.** MCP
  has no server-to-client `resources/list` or `prompts/list`; gork answers them
  anyway (see [MCP servers](#mcp-servers)), and a server that asks gets gork's
  files and skills rather than its own. A server's own resources and prompts
  are reached by the model through the `mcp__<server>__resources` and
  `mcp__<server>__prompts` tools. `sampling/createMessage` is the legitimate
  direction, and it costs a real API call.
- **The TUI is only partly covered by the test suites.** They drive the
  trust prompt, approvals, Esc, a pasted block, the reply arriving as it
  streams, `/effort`, `/save`, `/load`, `/resume`, `/compact`, `/new` and
  `/quit`; the rest was checked by hand. MCP is driven over both stdio and
  HTTP.
- **Path confinement is check-then-open.** A symlink swapped in between can
  escape it. That stops a model, not a hostile local user.
- **Streaming was checked against one real service.** It passes against the
  test servers for both protocols, and against OpenRouter's
  `chat/completions` (a streamed tool call included); no streamed reply has
  been tried against api.anthropic.com. `stream = no` turns it off if a
  server's stream does not agree with gork.

## Working on gork

[docs/HACKING.md](docs/HACKING.md) has the layout of the source, how the
loop works, how to add a tool and how to run the tests;
[docs/TODO-FEATURES.md](docs/TODO-FEATURES.md) lists planned features and
build flags; [docs/TODO-VMS.md](docs/TODO-VMS.md) the recipes that rebuild
the test VMs under [testing/vm/](testing/vm/);
[CONTRIBUTING.md](CONTRIBUTING.md) says how to send reports and changes.

## Licence

gork is free software: you can redistribute it and modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version. It comes with no warranty. The full text is in [LICENSE](LICENSE).

The vendored [cJSON](cJSON/) is under the MIT licence, which is at the top
of its files.
