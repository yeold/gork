# Building gork on Plan 9

Back to [all systems](../BUILD.md).

Two releases: **9front** (11952, amd64) and **Fourth Edition** (4e, 2002,
386). Both through APE, their POSIX environment. There is no curses, so
the TUI writes ANSI/VT100 escape sequences to `/dev/cons` itself
(`p9curses.c`): on the serial console the terminal at the other end
interprets them, and in rio run gork under `vt(1)`, which does too.
`plan9.c` supplies `realpath`, and on 4e also `mkstemp` (its APE libc has
none). `pcc` predefines nothing of its own, hence `-DGORK_PLAN9`:

```sh
for f in main relay mcp tui p9curses plan9 cJSON/cJSON; do
    pcc -DGORK_PLAN9 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -DGORK_NO_A2A \
        -D_POSIX_SOURCE -D_BSD_EXTENSION -D_SUSV2_SOURCE \
        -D_C99_SNPRINTF_EXTENSION -c $f.c
done
pcc -o gork main.6 relay.6 mcp.6 tui.6 p9curses.6 plan9.6 cJSON.6
```

(in `rc`, the loop is `for(f in main ...){ ... }`). On 4e the object suffix
is `.8` instead of 9front's `.6`; `pcc` is the same APE driver. The
`setsid()` in the MCP child (`mcp.c`, under `GORK_PLAN9`) is needed on 4e:
there APE's `fork()` keeps the parent's note group, so `mcp_stop`'s
`kill(pid, SIGTERM)` would otherwise post the note to gork and the shell
it runs in as well.

Run gork from `ape/psh`: it sets `HOME` from `$home`, and puts APE's `sh`
at `/bin/sh`, which `run_command` and MCP servers written in sh want (from
plain `rc`, `run_command` falls back to `/bin/ape/sh`). The fake API in
`testing/` needs a loopback interface: 4e's `termrc` sets up `127.0.0.1`
already, while 9front does not — there run
`ip/ipconfig loopback /dev/null 127.1`.

Batch mode, MCP on stdio and over HTTP and the TUI work on both releases,
tested in QEMU on the serial console (`testing/vm/9front/`,
[`testing/vm/plan9-4e/`](../../testing/vm/plan9-4e/README.md); the latter
installs 4e from the 9p.io CD with its own scripts). The TUI reads keys
and writes its ANSI screen on `/dev/cons` directly; `/tmp` holds its
capture file, and the screen is 24x80 unless `LINES`/`COLS` are set.
