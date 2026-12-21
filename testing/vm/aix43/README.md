# AIX 4.3.3 on QEMU 40p (PReP)

gork on AIX 4.3.3 for PReP: the ready-made image from the archive.org item
`aix433_qemu` (AIX 4.3.3 installed, root without a password, gcc 2.8.1 as
`/usr/local/bin/xgcc`, xlC 1.3), booted on QEMU's `40p` machine with the
item's 40p Open Firmware ROM (serial console) and the item's patched
`qemu-system-ppc` 3.0.92 -- stock QEMU 11 loads the boot image and then
hangs.  gork needs no source change: it builds in the guest with `xgcc`
and passes `testing/vmcheck.sh`.

```
testing/vm/aix43/fetch.sh          # the media, once (archive.org, sha256 checked)
testing/vm/aix43/up.sh             # boot, "boot disk", login root (~10 min)
testing/vm/aix43/provision.sh      # sources on an ISO, build, checks
```

`$GORK_VM/aix43` (default `~/.cache/gork-vm/aix43`) holds `dl/` (the
vmdk.7z and the unpacked `disk0.vmdk`, the ROMs, the pcnet floppy image,
the patched qemu binary), `disk.qcow2` (a copy-on-write overlay on the
vmdk, so the fetched image is never written), `ser.log`/`ser.in` (serial
console), `mon.sock`, `xfer/` and `x.iso` (the CD carrying the sources
into the guest).

- `fetch.sh` downloads from `https://archive.org/download/aix433_qemu`:
  `disk0.vmdk.7z`, `q40pofw-serial.rom`, `efi-pcnet.rom`, `pcnet-aix.iso`
  and `qemu-system-ppc`, each with its sha256 pinned, and unpacks the vmdk
  with `7z` (the QEMU container has it: `p7zip-full` in
  `testing/vm/lib/Containerfile.qemu`).
- `up.sh` starts QEMU (40p, 128 MB -- 256 is refused; `-L dl` for the
  firmware; serial on `$W/ser.sock` logged by `../lib/ser.py`, monitor on
  `$W/mon.sock`; pcnet NIC on QEMU's user network, guest 10.0.2.15, host
  10.0.2.2, telnet on host 2334).  The disk overlay is `-hda`: the
  patched 40p QEMU does not support `if=ide`.  The firmware tries a
  network boot, says `Boot load failed` and waits at `ok`: `up.sh` sends
  `boot disk`, waits for `Console login:` (a minute or two under TCG)
  and logs in as root (no password), leaving a `# ` ksh prompt.
- `provision.sh` puts the sources and `testing/` (vmcheck.sh, fakeapi.c,
  mcp.sh) on an ISO (`genisoimage -r`, tar `--format=v7`: AIX tar 4.3.3
  reads only v7), swaps it into SCSI CD 2 through the monitor (`change
  scsi0-cd2`), mounts it with `mount -v cdrfs -o ro /dev/cd0 /cdrom` and
  runs commands on the serial console through `../lib/sh.py`.  It builds
  with `PATH=/usr/local/bin:$PATH; xgcc -O -c ...; xgcc -o gork ... -lcurses
  -lm` (including `acp.c`), builds `testing/fakeapi.c` the same way, and
  runs `testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh`.  The shell
  commands run in root's login shell, so a `|| exit 1` in a loop would
  log the console out: the build sets `ok=0` and breaks instead.
- Notes: AIX `grep` takes lines up to 2048 characters, `ld` cannot
  overwrite a running binary, and AIX `ps`/`date` differ from vmcheck's
  expectations (`ln -s` exists, so the symlink check runs).
- Checked on 2026-12-21: fetch, boot, build, fakeapi and all 11
  `vmcheck.sh` checks pass (gork 304238 bytes, gcc 2.8.1, bookworm QEMU
  image).

To stop: `podman rm -f gork-vm-aix43` (or kill the pid in `$W/qemu.pid`
when QEMU runs on the host).
