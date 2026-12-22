# QNX Neutrino 6.2.1 (Non-Commercial Edition)

The 2003 free edition: installs from its CD in QEMU, builds gork with
its gcc 2.95.3 (`ntox86-gcc`) and its own ncurses, and passes
`testing/vmcheck.sh` (11 checks) over loopback.  The base system has no
compiler: the packages are on the same CD under `rep621`.

## Media

The archive.org item `qnx_momentics_6.2.1`, file `qnxnc621.iso` (a QNX
Momentics magazine cover CD, NC licence: non-commercial use).  Its
sha256 is pinned in `fetch.sh`.

## Scripts

    testing/vm/qnx6/fetch.sh        download the CD, once
    testing/vm/qnx6/up.sh i         blank 2 GB disk, boot the CD installer
    testing/vm/qnx6/install.py      drive the text installer, uncheck Photon
    testing/vm/qnx6/up.sh           boot the disk, log in root (text console)
    testing/vm/qnx6/provision.sh    network, dev tools, gork, checks
    testing/vm/qnx6/con.py CMD      run one command on the VGA text console

`provision.sh` runs everything after the install by itself.

## QEMU machine and console

`up.sh` starts QEMU (pc, 256 MB, pentium3): IDE 0 `$W/qnx.qcow2`
(qcow2, 2 GB), the CD on IDE 2 (the installer ISO; `provision.sh` swaps
it for the sources ISO through the monitor), an ISA NE2000 at 0x300
IRQ 9 on QEMU's user network (telnet on 2326, forwarded by QEMU inside
the podman container or on the host), monitor on `$W/mon.sock`, `-vga
std -display none`.

The installer is a text-mode menu on the VGA console, so `install.py`
uses `lib/vmcon.py` (screen at 0xB8000, `sendkey`).  The first boot of
the installed disk runs QNX's graphical video dialog at 640x480; that
is handled with monitor `screendump`, `mouse_move` and `mouse_button`:
click the "Always boot into the Photon graphical environment"
checkbox at (126, 369) in the 640x480 screen, then Done at (+344, +38).
That writes `/etc/system/config/nophoton`, so every later boot goes to
a text `login:` (root, no password), which `up.sh` waits for and logs
into.  Leaving Photon on would leave a graphical login with no way for
the script to reach a shell.

`up.sh i` boots the CD; `install.py` drives it: F3 install, F1 to
continue, F1 to accept the NCEULA, F1 for the whole 2047 MB partition.
The files copy in about 30 seconds; press a key to reboot; after the
video dialog is clicked Done, `install.py` quits QEMU.

## Provisioning and quirks

The installed system has no network configuration.  `provision.sh`
first writes `/etc/rc.d/rc.local` on the VGA text console (rc.sysinit
sources it when present):

    mount -Tio-net -o ioport=0x300,irq=9,mac=525400123456 /lib/dll/devn-ne2000.so
    ifconfig en0 10.0.2.15 netmask 255.255.255.0 up
    route add default 10.0.2.2
    /usr/sbin/inetd

then syncs, cold-boots, and from then on runs commands over telnet with
`qnx6/telnet.py` (host port 2326 into the guest; in podman mode the
helper runs inside the container via `podman exec gork-vm-qnx6 ...`, as
QEMU's host forward is on the container's loopback).  QNX's tty cuts
lines at about 256 bytes, so `telnet.py` writes each command to a file
line by line and runs it with `sh`.

Development tools come from the installer CD's `rep621` directory as
`.qpk` files (gzipped tar, `qnx/<pkg>/<ver>/{usr, x86/...}`).  The
script copies the needed packages to `/tmp/qpk` before swapping in the
sources ISO:

- `binutil-2.10.1A-{qnx,x86-qnx}.qpk` and
  `binutil-dev_x86-2.10.1A-{qnx,x86-qnx}.qpk`
- `gcc-2.95.3A-qnx.qpk`, `gcc-dev_x86-2.95.3A-{qnx,x86-qnx}.qpk`
- `make-3.79.1-{qnx,x86-qnx}.qpk`
- `os-dev-2.1.3/2.1.4` and `os-dev_x86-2.1.3/2.1.4`
- `os-devtools` / `os-devtools_x86`, 2.1.3 and 2.1.4, each with the
  `-x86-qnx` variant where present

QNX's GNU tar 1.13 was extracted into a scratch directory first: tar
`-x` straight into `/` aborts on `chmod`/`chown` of existing
directories (`Not supported` on qnx4), leaving only some files.  The
unpacked trees are then copied with `cp -R -f src/. dst/`.  Each
package's `x86/` subtree goes both to `/x86` and stripped into `/usr`,
`/etc`, `/lib`: the base system keeps the two trees hardlinked, and gcc
looks for its `cpp0` under `/usr/lib/gcc-lib/ntox86/2.95.3qnx-nto`.
The package link scripts make only `as` and the gcc names; the script
also makes `ld`, `ntox86-ld`, `ntox86-as` and `make`.

gork is built with `ntox86-gcc -O -DGORK_TUI -DGORK_MCP` (the recipe in
[docs/build/qnx.md](../../../docs/build/qnx.md), plus `acp.c`, which is
compiled in on QNX).  `testing/fakeapi.c` builds with `-lsocket`; the
checks run inside the guest against loopback.  QNX's terminal type
`qansi` shows dim text as black, so the TUI uses plain text there.

Checked on 2026-12-22 (podman with the bookworm QEMU container, QEMU
7.2.22): fetch, scripted install from a blank disk, text root login,
network/telnet, dev tools from the CD, gork 202931 bytes, fakeapi 9615
bytes, and all 11 `vmcheck.sh` checks pass.

To stop: `podman rm -f gork-vm-qnx6` (or kill `$W/qemu.pid` when QEMU
runs on the host).
