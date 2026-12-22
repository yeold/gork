#!/usr/bin/env python3
"""install.py: install Dell UNIX SVR4 Issue 2.2 on $W/disk.img.

Run after `testing/vm/svr4/up.sh i` (which boots boot.img and stops at
"Insert the SYSTEM diskette").  The installer is the floppy installer:
the SYSTEM floppy is swapped in, media 3 (floppy), default whole-disk
UNIX partition and the recommended slices, then the 31 Base System
floppies base0..base30 are swapped into floppy0 through the QEMU
monitor with `change floppy0` while the script waits for each "Floppy
Disk N of 30" prompt.  After the base system: 2 (End Installation), the
machine information form (dell, 10.0.2.15, mask 255.255.255.0,
gateway 10.0.2.2), time zone MET-1DST, reboot, accept the licence, and
log in root (no password) on the VGA console (lib/vmcon.py).
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from vmcon import Console

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "svr4")
c = Console(W)
c.prompt_line = r"^\S* # *$"
hr = lambda t: (print("== " + t), sys.stdout.flush())

def flop(name):
    c.mcmd("change floppy0 /vm/dfd/" + name)
    time.sleep(0.4)

hr("boot floppy: catalyst/system")
c.wait(r"Insert the SYSTEM diskette", 60)
flop("system.img")
c.key("ret")
c.wait(r"Please specify the installation media:", 60)
c.typ("3"); c.ret()

hr("partition and slices")
c.wait(r"recommended default partitioning", 60)
c.typ("y"); c.ret()
c.wait(r"Is this configuration acceptable\?", 120)
c.typ("y"); c.ret()

hr("base system floppies 0..30")
c.wait(r"Floppy Disk 0 of 30 and strike ENTER", 300)
for i in range(31):
    flop("base%d.img" % i)
    c.key("ret")
    if i < 30:
        c.wait(r"Floppy Disk %d of 30 and strike ENTER" % (i + 1), 120)
    else:
        c.wait(r"2\) End Installation", 120)

hr("end installation, machine information")
c.typ("2"); c.ret()
c.wait(r"Please Input Machine Information", 60)
def field(val):
    c.key("spc")
    if val:
        c.typ(val)
    c.key("ret")
    time.sleep(0.2)
field("dell")
field("10.0.2.15")
field("")                 # domain name (UUCP default cleared)
field("")                 # nameserver IP
field("255.255.255.0")    # subnet mask
field("gateway")          # default gateway name
field("10.0.2.2")         # gateway IP
c.wait(r"Is this configuration correct", 30)
c.key("y"); c.key("ret")

hr("time zone")
c.wait(r"Please enter your time zone", 60)
c.typ("MET-1DST"); c.ret()
c.wait(r"Set timezone to MET-1DST", 30)
c.key("y"); c.key("ret")

hr("reboot and licence")
c.wait(r"Press any key to reboot", 120)
c.key("spc")
c.wait(r"agree to their terms", 120)
c.key("y"); c.key("ret")

hr("first time setup (OA&M)")
c.wait(r"Console Login:", 120)
c.typ("setup"); c.ret()
c.wait(r"start OA&M", 30)
c.key("ret"); time.sleep(1)
# CMD-MENU (F7) then 'exit' in the command menu: RIGHT RIGHT ENTER
c.mcmd("sendkey f7"); time.sleep(0.5)
c.key("right"); c.key("right"); c.key("ret")
c.wait(r"Console Login:", 30)

hr("root")
c.typ("root"); c.ret()
c.wait(r"(?m)^/ # *$", 60)
c.cmd("sync", 30)
# Quit QEMU: a warm reboot from SVR4 makes Dell's power monitor think
# the battery is at 1% and power off 30 s after login.  The next boot
# must be a fresh QEMU start (up.sh).
try:
    c.mcmd("quit")
except Exception:
    pass
print("install.py: Dell Unix SVR4 installed on $W/disk.img (QEMU stopped; run up.sh)")
