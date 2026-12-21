#!/usr/bin/env python3
"""install.py: install the Minix 2.0.4 (i386) skeleton on $W/disk.img.

Run after `testing/vm/minix2/up.sh i` (which boots the installation
floppy with ROOT.MNX and USR.MNX attached as raw disks c0d1 and c0d2).
The script drives the VGA console through the QEMU monitor (lib/vmcon.py):
it starts the boot monitor with `ramimagedev = c0d1` (ROOT.MNX as a disk,
since QEMU's floppy driver loses blocks), answers the /usr question with
c0d2 (USR.MNX), makes /dev/fd1 an alias for c0d1 so the Minix `setup`
script reads the root image from a disk, and runs setup.  Then it does
by hand what setup fails to do on its own: setup runs from the RAM disk
and its `mount /dev/ram /root` fails with "Resource busy", so the root
copy, /etc/fstab, installboot and edparams are done once setup exits.
It ends with the guest halted; `up.sh` then boots the installed disk.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from vmcon import Console, PROMPT

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "minix2")
con = Console(W)
hr = lambda t: (print("== " + t), sys.stdout.flush())

hr("boot monitor")
con.wait(r"Press ESC to enter the monitor", 90)
con.key("esc")
con.wait(r"fd0>", 30)
con.typ("ramimagedev = c0d1"); con.ret()
con.wait(r"fd0>", 20)
con.typ("boot"); con.ret()

hr("installation ram disk")
con.wait(r"Finish the name of device to mount as /usr: /dev/", 120)
con.typ("c0d2"); con.ret()
con.wait(r"login:", 180)
con.typ("root"); con.ret()
con.wait(PROMPT, 60)

hr("partition and the /dev/fd1 alias")
con.cmd("partition -m /dev/c0d0 81:0+*")
con.cmd("rm /dev/fd1")
con.cmd("mknod /dev/fd1 b 3 5")

hr("setup")
con.typ("setup"); con.ret()
con.wait(r"Are you sure you", 60)
con.typ("y"); con.ret()
con.wait(r"(?m)^: *$", 90)
con.ret()
con.wait(r"Keyboard type\?", 60)
con.ret()
con.wait(r"Minix device names", 120)
con.ret()
con.wait(r"Type '\+' or '-' to change", 120)
con.typ("q")
con.wait(r"Please finish the name of the primary partition", 60)
con.typ("c0d0p0"); con.ret()
con.wait(r"Size in kilobytes\?", 60)
con.ret()
con.wait(r"Hit return if everything looks fine", 60)
con.ret()

hr("setup copies (until its /dev/ram mount fails)")
con.wait(r"Resource busy", 600)
time.sleep(1)

hr("finish the root copy, fstab, boot block and parameters")
con.cmd("mount /dev/c0d1 /root && cpdir /root /mnt && umount /dev/c0d1 && cpdir -f /dev /mnt/dev", 300)
con.cmd("echo root=/dev/c0d0p0s0 > /mnt/etc/fstab; echo usr=/dev/c0d0p0s2 >> /mnt/etc/fstab")
con.cmd("umount /dev/c0d0p0s0")
con.cmd("installboot -d /dev/c0d0p0s0 /usr/mdec/bootblock /boot")
con.cmd("installboot -m /dev/c0d0 /usr/mdec/masterboot")
con.cmd("edparams /dev/c0d0p0s0 'rootdev=c0d0p0s0; ramimagedev=c0d0p0s0; "
        "ramsize=1024; DPETH0=300:9:0; servers=inet; save'")

hr("halt")
con.cmd("sync")
con.typ("halt"); con.ret()
time.sleep(3)
print("install.py: installed $W/disk.img")
