# A gork client for ZealOS

Back to [all systems](../BUILD.md).

ZealOS and Shrine are the TempleOS forks that add a TCP/IP stack and
drivers for the network cards QEMU emulates (PCnet among them). They are
64-bit, ring 0, and their programs are HolyC, compiled by the system
itself: there is no libc, no curses, and no gork build runs there.
[zealos/GORK.HC](../../zealos/GORK.HC) is a separate program that speaks
the same Messages API (`POST /v1/messages`, plain HTTP to gork-relay or
`testing/fakeapi.c`), prints the reply and runs `read_file`, `write_file`
and `list_dir` on the system's own files. No `run_command`, no MCP, as on
DOS.

## Run

Put the client on a disk ZealOS can read. The live CD is RedSea, not
ISO9660, so patch the image with [testing/redsea.py](../../testing/redsea.py):

```python
import redsea
data = open('ZealOS-PublicDomain-BIOS.iso', 'rb').read()
rs = redsea.RedSea.from_image(data)
rs.add_file('/Home', 'GORK.HC', open('zealos/GORK.HC', 'rb').read())
open('zealos-cli.iso', 'wb').write(rs.data)
```

(Or copy it to a writable disk and `#include "C:/GORK.HC"`.) Boot it in
QEMU on a q35 machine with a PCnet card (the test below has the command
line), answer the two `/Once.ZC` questions with `n`, and from the
terminal:

```
#include "::/Home/GORK.HC"
Gork("list the files here");
Gork("read NOTE.TXT", "10.0.2.2", 8099);
```

The include compiles the network stack (`::/Home/Net/Load.ZC`) and brings
it up on the way: on one vCPU under TCG that takes one to three minutes,
with the PCnet driver's NetLog window (`PCNET INIT ...`) partway through.
`Gork` takes the task and, optionally, the relay's host and port; the
globals at the top of the file set the defaults: `gork_host` (10.0.2.2),
`gork_port` (8099), `gork_model`, `gork_key`, `gork_max_tokens`,
`gork_path` (`/v1/messages`; OpenRouter's Anthropic endpoint is
`/api/v1/messages`) and `gork_http_host` (the `Host:` header; `NULL`
sends `gork_host`). It asks for a DHCP address when the stack has none
(`NetConfigure`). Through `gork-relay` on a host's 10.0.2.2:8444, set
`gork_path`, `gork_http_host` and `gork_key` for the upstream API.

Drive letters matter on ZealOS: the live CD is T:, a second ATA disk is
C: and is not mounted at boot -- call `MountAHCIAuto;`, then `Cd("C:/")`.
The client saves the current directory and drive before including the
stack and restores both afterwards, because `Load.ZC` changes them.
Writing to the live CD hangs in a kernel drive-write retry loop, so keep
the working directory on a writable disk (a second disk, a RAM disk).

## Test

```
python3 testing/zealostest.py [--iso ISO] [--qemu CMD]
```

The script patches the release ISO with the client and a `/Once.ZC` that
mounts a RedSea data disk (built by `testing/redsea.py`) at C:, includes
the client and calls `Gork("go")`. It boots QEMU (q35, AHCI CD and disk,
PCnet, user network) and serves `testing/fakeapi.c` on the host. It checks
the two requests in `fakeapi.log`: the `go` turn gets four tool calls from
the fake API (list_dir, write_file, read_file, run_command), the client
runs the three it has and answers the fourth with an error, echoes the
assistant turn verbatim, and reads `out.txt` back (`a\nb\n`); and the file
is on the data disk image. Needs `qemu-system-x86_64` (or `$GORK_QEMU`),
`cc`, and the ZealOS BIOS release ISO in `$GORK_ZEALOS_ISO` or
`$GORK_VM/zealos/ZealOS-PublicDomain-BIOS-*.iso` (from
<https://github.com/Zeal-Operating-System/ZealOS/releases>).

Checked 2026-12-19 on the 2026-12-08 BIOS release (QEMU, q35, PCnet):
`testing/fakeapi.c` (a tool_use round trip and the fake API's text reply),
and a real model -- `deepseek/deepseek-v4.1-flash-1214` on OpenRouter
through `gork-relay` on the host (`gork_path = "/api/v1/messages"`,
`gork_http_host = "openrouter.ai"`; the model called list_dir and
read_file and reported a file's contents). Not tried: Shrine, real
hardware, a real NIC, an Anthropic key straight to api.anthropic.com.

## HolyC notes

Things a C programmer trips over; the compiler accepts some silently and
stops with a puzzling message on others:

- no `continue` and no `?:` operator;
- a double-quote char literal is `'\"'`, not `'"'`;
- `#include` executes the file's top-level statements at compile time and
  can change the current drive and directory;
- `MAlloc` does not clear; `CatPrint(buf, fmt, ...)` appends at the first
  NUL;
- `"fmt", args;` as a statement prints to the current doc.
