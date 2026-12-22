#!/usr/bin/env python3
"""install.py: install QNX Neutrino 6.2.1 (Non-Commercial Edition) on
$W/qnx.qcow2.

Run after `testing/vm/qnx6/up.sh i`, which boots the CD installer.  The
installer itself is a text-mode menu driven on the VGA console
(lib/vmcon.py): F3 install, F1 to confirm, F1 to accept the NCEULA, F1
for the whole 2047 MB partition, then the files are copied in about 30
seconds and it asks for a key to reboot.

The first boot of the installed disk runs QNX's graphical video
configuration dialog (640x480).  The script clicks the "Always boot
into the Photon graphical environment" checkbox off and then Done, so
the next boot (and every one after) goes to the text login, not Photon;
then it stops QEMU.  `up.sh` boots the disk and logs in root.
"""
import os, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from vmcon import Console

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "qnx6")
c = Console(W)
hr = lambda t: (print("== " + t), sys.stdout.flush())

def shot(path):
    mon = path if c.host else "/vm/" + path
    c.mcmd("screendump " + mon)
    time.sleep(0.6)
    try:
        f = open(c.vga_out if False else os.path.join(W, path), "rb")
    except OSError:
        return None
    d = f.read(64)
    m = re.match(rb"P6\n(\d+) (\d+)\n", d)
    return (int(m.group(1)), int(m.group(2))) if m else None

def move(x, y):
    # A fresh QEMU starts the pointer at (0,0); QEMU's PS/2 mouse is
    # relative, so these are the coordinates from that corner.
    c.mcmd("mouse_move %d %d" % (x, y)); time.sleep(0.3)

def click():
    c.mcmd("mouse_button 1"); time.sleep(0.25)
    c.mcmd("mouse_move 1 0"); time.sleep(0.15)
    c.mcmd("mouse_button 0"); time.sleep(0.15)
    c.mcmd("mouse_move -1 0"); time.sleep(0.4)

hr("boot menu: F3 install")
c.wait(r"F3 - Install QNX", 180)
c.key("f3")
c.wait(r"Press F1 to continue", 60)
c.key("f1")
hr("license: F1 accept")
c.wait(r"End User License Agreement", 120)
c.key("f1")
hr("partition: F1 all")
c.wait(r"Please select the size of the partition", 60)
c.key("f1")

hr("copying files")
c.wait(r"Installation complete", 300)
c.key("spc")

hr("first boot: graphical video dialog (wait for 640x480)")
t0 = time.time()
while time.time() - t0 < 300:
    time.sleep(3)
    dims = shot("shots/install-dialog.ppm")
    if dims == (640, 480):
        break
else:
    sys.exit("install.py: no 640x480 graphical dialog after reboot")

time.sleep(3)
hr("uncheck Photon, click Done")
move(126, 369)          # the 'Always boot into the Photon...' checkbox
click()
time.sleep(1)
move(344, 38)           # from the checkbox to Done (470, 407)
click()
time.sleep(5)
try:
    c.mcmd("quit")
except Exception:
    pass
print("install.py: QNX 6.2.1 installed on $W/qnx.qcow2 (run up.sh)")
