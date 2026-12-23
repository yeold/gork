# BeOS R5 (5 PE Max Edition 2.1) in QEMU

gork on BeOS R5, Intel, in QEMU from the free BeOS 5 PE Max Edition 2.1
CD.  The live image `dl/maxfix.img` is used as the disk: the Max boot
floppy (`dl/boot.img`) stays the boot device, because the disk image
will not boot by its own boot code.  Networking is configured once
through the real Network prefs (a Pillow-calibrated mouse/keyboard
script over the QEMU monitor), then provisioning is over telnet with
Be's Developer Tools and ncurses 5.9 built in the guest.

```sh
testing/vm/beos/fetch.sh           # CDs, images from them, ncurses
testing/vm/beos/up.sh i            # fresh disk.img, boot Max live
testing/vm/beos/install.py         # Network prefs: rtl8139, telnet, reboot
testing/vm/beos/up.sh              # boot the configured disk
testing/vm/beos/provision.sh       # devtools, ncurses 5.9, gork, checks
```

`$GORK_VM/beos` (default `~/.cache/gork-vm/beos`) holds `dl/max.iso`
(archive.org `Beos5.0screen`, BeOs 5 PE.iso, sha256 pinned), the two
images unpacked from it (`max.img`, `floppyP4.img`), `maxfix.img` (the
live BFS image with UserBootscript opening a Terminal and the zz serial
driver's ELF magic broken; otherwise zz crashes input_server in QEMU and
the Deskbar dies), `boot.img` (the 1.44 MB floppy at offset 51200 of
`floppyP4.img`), `dl/devtools.zip` (from archive.org
`ftp.Be.com_5-12-2001`, `BeOS5-DevTools.zip` inside the ISO, sha1
pinned), `dl/ncurses-5.9.tar.gz` (invisible-mirror.net, sha256 pinned),
`disk.img`, `xfer.iso`, `mon.sock`.

- `fetch.sh` downloads the two CDs and ncurses, checks the SHA-256 /
  SHA-1, extracts the images with 7z (host `7z` or the QEMU container)
  and runs `img.py` to derive `maxfix.img` and `boot.img`.
- `up.sh i` copies `dl/maxfix.img` to `disk.img` (reflink when possible)
  and boots it with the Max floppy, QEMU `-netdev user` rtl8139, host
  port 2325 forwarded to guest telnet.  BeOS needs QEMU 10 (Debian
  trixie, `beos/Containerfile`, image `gork-vm-beos-qemu`): with the
  bookworm QEMU 7.2 in `../lib/Containerfile.qemu` the hostfwd TCP
  connection sits in SYN_SENT and the guest never answers.
- `install.py` drives the GUI through `gui.py` (monitor `sendkey`,
  `mouse_move` in 1-pixel steps from the top-left corner, calibrated
  factor 1.08).  It clears the Deskbar error and swap dialogs, opens
  `/boot/beos/preferences/Network` from the Terminal, sets Identity
  (`beos`, DNS 10.0.2.3 / 0.0.0.0), selects the Realtek 8139 interface
  and sets 10.0.2.15 / 255.255.255.0 / gateway 10.0.2.2, enables FTP and
  Telnet with login `baron` (empty password; the account's password is
  gork123), saves and restarts networking, then resets the machine.
  Note the BeOS Terminal drops fast keystrokes: `gui.typ` waits 0.16 s
  per key.  `sed` has no `-i`, so the ncurses `NCURSES_BOOL` change uses
  a temp file.
- `provision.sh` logs in with `sh.py` (telnet, baron/gork123; commands
  run from a file because the tty takes 256 bytes a line), puts
  `DevTools.zip`, ncurses 5.9, the gork sources and three shell scripts
  on `xfer.iso`, swaps the CD via the monitor (`change ide1-cd0`),
  mounts it with `mountvolume CDROM` (-> `/CDROM`), unzips the Be
  Developer Tools into `/boot`, builds ncurses with
  `--prefix=/boot/home/config` (about 27 min configure + 40 min make
  under TCG), builds gork with Be's gcc 2.9 (`main relay tui mcp beos
  cJSON/cJSON`, `-DGORK_TUI -DGORK_MCP`, `-lncurses -lnet`), builds
  `testing/fakeapi.c` and runs `testing/vmcheck.sh`.

Notes: no job control in BeOS R5, so Esc cannot stop a command in the
TUI; gork's timeout still ends it.  TUI needs `TERM=beterm`.

Checked on 2026-12-22: fresh `maxfix.img` boot, `install.py` Network
prefs through telnet on 2325 (`uname -a` -> `BeOS beos 5.0 1000009 BePC
unknown`), and the `provision.sh` ISO/CD mount path.  The full 67-minute
ncurses build and vmcheck run were not repeated end to end for this
commit; they were run in October 2026 on the recorded disk.

To stop: `podman rm -f gork-vm-beos` (or kill `$W/qemu.pid` on host).
