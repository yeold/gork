# Mac OS X 10.4 Tiger (PowerPC) in QEMU

Mac OS X 10.4 Tiger on QEMU's `mac99` (a G4): the retail DVD with Xcode
2, a 4 GB disk, ssh on 127.0.0.1:2328.  The system `cc` 4.0 (gcc 4.0)
and ncurses build gork and `testing/fakeapi.c`, and all 11
`testing/vmcheck.sh` checks pass.

```sh
testing/vm/tiger/fetch.sh       # 10.4 DVD (.toast) from archive.org
testing/vm/tiger/up.sh i        # blank 4 GB disk, boot the DVD
# install Tiger and configure it by hand (below)
testing/vm/tiger/up.sh          # boot the installed disk
testing/vm/tiger/provision.sh   # upload over ssh, build, checks
```

`$GORK_VM/tiger` holds `dl/tiger.toast` (the SHA-256-pinned DVD image,
archive.org item
`691-5305-A2ZMac_OS_X_v10.4_Tiger._Includes_Xcode_2._Install_Disc_2005_DVD`),
`disk.qcow2` (the installed system), `id_tiger`/`id_tiger.pub` (made by
`up.sh` if missing; put the `.pub` in the guest's `authorized_keys`),
`mon.sock` (the QEMU monitor), `shots/`, `xfer/`.

## QEMU machine

`up.sh` runs `qemu-system-ppc -M mac99,via=pmu -cpu G4 -m 512 -display
none -g 1024x768x32` with a sungem NIC on QEMU's user network
(`hostfwd tcp::2328-:22`), a usb-kbd, an IDE disk at `/vm/disk.qcow2`
and the DVD at `/vm/dl/tiger.toast`, in the podman container
`gork-vm-tiger` (image `gork-vm-tiger-qemu` from `Containerfile`,
Debian trixie: qemu-system-ppc, qemu-utils, vgabios with its `.bin`s
linked into `/usr/share/qemu` — QEMU 10 looks for `vgabios-stdvga.bin`
there — python3 and python3-pyte for the hand TUI drivers).  There is
no display: the screen goes through the monitor socket (`-monitor
unix:/vm/mon.sock`) with screendumps and `sendkey`/mouse commands.
`up.sh i` makes a fresh blank disk with `qemu-img` and boots the DVD;
`up.sh` boots the installed disk.  `g.sh CMD` runs a command as `gork`
over ssh with the old algorithms and 1024-bit RSA OpenSSH 3.8 needs:
`KexAlgorithms=+diffie-hellman-group14-sha1,...`, `HostKeyAlgorithms=+ssh-rsa`,
`PubkeyAcceptedAlgorithms=+ssh-rsa`, `RequiredRSASize=1024`, and
`StrictHostKeyChecking=no`.

## Installing Tiger (manual, graphical)

1. `up.sh i`, then drive the monitor: take a screendump, send keys and
   relative mouse movements (Tiger ignores a USB tablet; the hand
   session pushed the pointer into a corner and moved in 8-pixel steps
   scaled by x1.39, landing within ~10 px).
2. At the installer, open Utilities > Terminal and erase the disk:
   `diskutil eraseDisk JournaledHFS+ Mac disk0`.
3. Run the installer with Customize: deselect printers, extra fonts and
   languages (the 4 GB disk does not need them).  The install takes
   about 25 minutes under TCG.
4. Setup Assistant: pick a keyboard, Cmd-Q at Registration and Skip,
   make the account `gork` with password `gork123`.
5. In a Terminal: `sudo launchctl load -w
   /System/Library/LaunchDaemons/ssh.plist`, and put
   `$W/id_tiger.pub` in `/Users/gork/.ssh/authorized_keys`.
6. Install Xcode Tools from the DVD (`sudo installer -pkg
   "/Volumes/Mac OS X Install DVD/Xcode Tools/XcodeTools.mpkg" -target
   /`, about 15 minutes).

`uname` on Tiger takes only `-s`, `-m`, `-n`, `-p`, `-r`, `-v` (no
`-a`), and `sw_vers` takes `-productVersion` alone.

The graphical install itself is not scripted and was not re-run for
this recipe; `disk.qcow2` for verification carries the hand-installed
system (with Xcode Tools and that key).

## Provisioning

`provision.sh` (`VM_TARBALL=tar.gz` sends another tree) checks ssh
(`g.sh 'echo READY'`), boots the VM if needed, uploads the sources with
`tar cf - ... | g.sh 'rm -rf w/gork && mkdir -p w/gork && cd w/gork &&
tar xf -'`, builds in `~/w/gork`:

    cc -O2 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -o gork main.c relay.c tui.c mcp.c cJSON/cJSON.c -lncurses -lm
    cc -O2 -o fakeapi testing/fakeapi.c

and runs `sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh`;
the output is kept in `$W/shots/vmcheck.out` and the script requires
`all checks passed`.  The TUI over ssh was tested by hand with a pty
(see `docs/BUILD.md`); `vmcheck.sh` is the batch check.

## What was verified when

On 2026-12-28 against the hand-installed disk (Tiger 10.4 with Xcode
Tools, `gork` account and `id_tiger.pub` in its `authorized_keys`):
`fetch.sh` matched the pinned SHA-256 of the DVD; `up.sh` booted QEMU
10 `mac99` in the podman container; `provision.sh` waited for ssh,
uploaded the tree, built gork (132264 bytes) and fakeapi (22140 bytes)
with cc 4.0, and all 11 `testing/vmcheck.sh` checks passed
(`all checks passed`).  The graphical install and the hand TUI test
were not re-run for this recipe.
