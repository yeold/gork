# NetBSD 11.0 virt68k in QEMU

gork on NetBSD 11.0 for m68k, in QEMU's `virt` machine (the NetBSD
virt68k port).  NetBSD's own installer, sysinst, runs on the serial line
and `install.py` drives it: no notes-only install, no screenshots.

```
testing/vm/netbsd-virt68k/fetch.sh              # the media (~190 MB), once
GORK_VM=~/.cache/gork-vm testing/vm/netbsd-virt68k/up.sh i
GORK_VM=~/.cache/gork-vm testing/vm/netbsd-virt68k/install.py   # sysinst -> disk
GORK_VM=~/.cache/gork-vm testing/vm/netbsd-virt68k/up.sh        # boot it, log in
GORK_VM=~/.cache/gork-vm testing/vm/netbsd-virt68k/provision.sh # build, check
```

`$GORK_VM/netbsd-virt68k` (default `~/.cache/gork-vm/netbsd-virt68k`):
`dl/` (the GENERIC kernel and the install ramdisk), `xfer/sets/` (the
sets and SHA512 from NetBSD's binary/sets), `nb.qcow2` (the 4 GB sparse
raw disk), `ser.log`/`ser.in` (serial console), `mon.sock`, `xfer/`
(what the guest fetches over HTTP from 10.0.2.2:8000).

- `fetch.sh` downloads from <https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.0/virt68k/>:
  `binary/kernel/netbsd-GENERIC.gz`, `installation/ramdisks/inst-ramdisk.fs`
  and the sets `base etc comp misc text kern-GENERIC.tgz`, checking each
  against NetBSD's SHA512 files (the sets land in `xfer/sets/`).
- `up.sh` boots `-M virt -m 256M` with the kernel given to QEMU
  (`-kernel`, `-initrd` for the installer), the disk as a virtio-blk
  device, a virtio NIC on the user network.  256 MB: at 1 GB the kernel
  panics at boot in rw_enter.  Because the kernel comes from QEMU it asks
  on every boot for root device (`ld0a`), then dump device, file system
  and init path (Enter takes the defaults); up.sh answers through
  `../lib/expect.py`.  With `i` the install ramdisk starts sysinst and
  up.sh also starts the HTTP server (`../lib/vm.sh vm_httpd_start`).
  Without it, up.sh waits for the login prompt and logs in as root
  (password gork123) with the console shell; serial input is `$W/ser.in`.
- `install.py` (sysinst via `../lib/expect.py`, which waits for text on
  the terminal screen as `../lib/screen.py` renders it): English; install
  to ld0 with the default partitions; custom sets Kernel (GENERIC), Base,
  /etc, Compiler tools, Miscellaneous, Text processing (no modules, no
  GPU firmware, no manuals, no X11); HTTP from `10.0.2.2:8000`, base dir
  empty, set dir `/sets` -- sysinst has no port field, so the port goes
  in the Host field; root password gork123; sshd enabled.  No user
  account: the scripts run as root on the console.
- `provision.sh`: tars the working tree (no generated autotools files),
  serves it, has the guest `ftp -o gsrc.tar http://10.0.2.2:8000/gsrc.tar`,
  and builds by hand -- the base sets have gcc and curses but no
  autoconf:

      cc -O2 -DGORK_TUI -DGORK_MCP -DGORK_ACP -DGORK_NO_A2A -DGORK_UNICODE \
          -o gork main.c relay.c serline.c tui.c mcp.c acp.c cJSON/cJSON.c \
          -lcurses -lterminfo -lm

  then builds `testing/fakeapi.c` and runs `sh testing/vmcheck.sh ./gork
  ./fakeapi ./testing/mcp.sh` (the base system has sh, awk, ps and date
  that it wants).

Checked 2026-12-20 from a fresh work directory (podman QEMU, TCG): the
media checksummed, sysinst run by install.py to "Installation complete",
the installed system booted, vmcheck.sh all checks passed.  The first
NetBSD 10.1/11.0 amd64 run (2026-10-20) also did the TUI over ssh and
looptest.py; on m68k the TUI is not scripted here.

To stop: `podman rm -f gork-vm-netbsd-virt68k`.

The installer's questions, if a menu ever changes in a newer 11.0 image:
the waits in install.py name the screen text it expects (`Shall we
continue`, `What would you like to do`, `Partition sizes ok`,
`Select your distribution`, `Available interfaces`, `Your host name`,
`Are they OK`, `http site`, `Hit enter to continue`, `New password`,
`Finished configuring`, `Installation complete`), and a failed run prints
the screen it was stuck on.
