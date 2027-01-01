# Mac OS X 10.3 Panther (PowerPC) in QEMU

Mac OS X 10.3 Panther on QEMU's `mac99` (a G4), using a prebuilt qcow2
from archive.org: it boots to the desktop, gets DHCP through the sungem
NIC, and, once ssh and Xcode Tools 1.5 are added as below, gcc 3.3 and
the system ncurses build gork and `testing/fakeapi.c` and all 11
`testing/vmcheck.sh` checks pass.  (The 10.0, 10.1 and 10.2 images are
left for a later run; 10.4 Tiger is `testing/vm/tiger/`.)

```
testing/vm/panther/fetch.sh       # MacOSPanther.img (qcow2) and Xcode Tools 1.5 ISO
testing/vm/panther/up.sh -s       # single-user root shell; enable ssh (below)
testing/vm/panther/up.sh          # boot the desktop normally
testing/vm/panther/provision.sh   # upload over ssh, build, checks
```

`$GORK_VM/panther` holds `dl/MacOSPanther.img` (1.5 GB qcow2, 15 GB
virtual, sha256 pinned), `dl/xcode-1.5.iso` (Xcode Tools 1.5 for 10.3,
sha256 pinned), `id_panther`/`id_panther.pub` (made by `up.sh`),
`mon.sock`, `shots/`, `xfer/`.

## QEMU machine and the prebuilt image

`up.sh` runs `qemu-system-ppc -M mac99,via=pmu -cpu G4 -m 512 -display
none -g 1024x768x32`, an IDE disk (`MacOSPanther.img`, qcow2), a sungem
NIC on QEMU's user network (`hostfwd tcp::2329-:22`), a usb-kbd and
`-monitor unix:/vm/mon.sock`, in the podman container `gork-vm-panther`
(image `gork-vm-panther-qemu` from `Containerfile`).  There is no
display: screen dumps and `sendkey` go through `mon.py`.

The image boots straight to the Panther desktop as user **flappybob**
(admin, no password known).  `en1` gets 10.0.2.15 and curl is present,
but there is no ssh (xinetd's `ssh` service is disabled) and no gcc.
`up.sh -s` adds `-prom-env boot-args=-s` and boots to a single-user root
shell, which is how the setup below is done.  The image is a single 15 GB
HFS+ volume dressed as `disk0`; rebooting without restarting QEMU keeps
the `-s` boot arg, so stop the container and run `up.sh` (no `-s`) after
the single-user edits.

## Enabling ssh (once)

In the single-user root shell (use the monitor screen; `up.sh -s`):

```
/sbin/fsck -fy
/sbin/mount -uw /
mkdir -p /var/root/.ssh /Users/flappybob/.ssh
echo '<contents of $W/id_panther.pub>' > /var/root/.ssh/authorized_keys
cp /var/root/.ssh/authorized_keys /Users/flappybob/.ssh/authorized_keys
chown -R 501:501 /Users/flappybob/.ssh
chmod 700 /var/root/.ssh /Users/flappybob/.ssh
chmod 600 /var/root/.ssh/authorized_keys /Users/flappybob/.ssh/authorized_keys
sed 's/disable.*/disable = no/' /etc/xinetd.d/ssh > /tmp/ssh.new
cp /tmp/ssh.new /etc/xinetd.d/ssh
sync
```

(GNU-style `sed -i` is not OS X 10.3's sed; the file is indented, so
match `disable.*`, not `^disable`.)  Then restart QEMU with `up.sh`
(without `-s`).  `g.sh` connects on 127.0.0.1:2329 with the old Kex,
host-key, cipher and MAC algorithms Panther's OpenSSH 3.8 needs; as root
it prints `Darwin`/`root` in reply to `uname -s`/`whoami`.

## Xcode Tools 1.5 (once)

With the VM booted and its HTTP server running from the container,
copy the ISO into `$W/xfer`, then in the guest:

```
podman exec -d gork-vm-panther sh -c 'cd /vm/xfer && exec python3 -m http.server 8000'
cp $GORK_VM/panther/dl/xcode-1.5.iso $GORK_VM/panther/xfer/
g.sh 'curl -s -o /tmp/xcode.iso http://10.0.2.2:8000/xcode-1.5.iso'
g.sh 'hdiutil attach /tmp/xcode.iso -nobrowse'
g.sh 'installer -pkg "/Volumes/Xcode Tools/XcodeTools.mpkg" -target /'
```

`installer` runs for several minutes under TCG (it prints nothing until
done in this ssh command; `ps -ax | grep installer` shows it working).
Afterwards `/usr/bin/cc` and `/usr/bin/gcc` are gcc 3.3 (build 1666) and
`/usr/bin/ld` is there.

## Provisioning

`provision.sh` (optionally `VM_TARBALL=tar.gz`) waits for ssh as
flappybob, uploads the sources with `tar cf - ... | g.sh '... tar xf -'`,
builds in `~/w/gork`:

    cc -O2 -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -o gork main.c relay.c tui.c mcp.c cJSON/cJSON.c -lncurses -lm
    cc -O2 -o fakeapi testing/fakeapi.c

and runs `sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh`.  Its
output is saved in `$W/shots/vmcheck.out`; `all checks passed` is
required.  On 2026-01-01 against the archive.org image with the setup
above, gork was 136768 bytes and fakeapi 16532 bytes, and all 11 checks
passed (the symlink check included; HFS supports them).  The TUI is not
re-run by `provision.sh`; see `docs/BUILD.md` for driving it over ssh
with a pty as on Tiger.

## Notes

- `up.sh` needs `$W/id_panther`; it creates a 2048-bit RSA key if missing
  (Panther's OpenSSH accepts it).
- The prebuilt image has no password for flappybob, so `sudo` is not
  usable until one is set; root ssh is used instead, and `g.sh` takes
  `PANTHER_USER=flappybob` for the build and checks.
- xinetd's ssh service needs `/etc/xinetd.d/ssh` `disable = no`; the
  SystemStarter list has no SSH item on 10.3.
- 10.0 Cheetah, 10.1 Puma, 10.2 Jaguar and Mac OS X Server 1.0
  (Rhapsody) are still untested; archive.org has QEMU images for 10.0
  and 10.2 and install CDs for the others.
