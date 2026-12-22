#!/usr/bin/env python3
"""install.py: install HP-UX 11i v1 (11.11) on $W/disk.img over the serial
console.

Run after `testing/vm/hpux11/up.sh i` (blank 8 GB disk, CD 1 in the drive).
Drives the text installer's wizard over the raw serial stream with the
screen parser (lib/screen.py) and lib/expect.py: terminal type 2 (VT100),
Install HP-UX, Media only + Guided Installation, then Next through every
wizard step with the defaults (the environment offered is HP-UX 11i Base
OS-32bit) and Finish.  When the install asks for CD 2, 3 or 4 it swaps
the ISO through the QEMU monitor with `change scsi0-cd2` and presses
Enter.  The install itself takes about 95 minutes under emulation (most
of it the CIM repository); then the script answers the first-boot
set_parms questions (no geocustoms, no networking, hostname hpux11, time
zone 4/4, clock correct, no root password) and logs in root.
"""
import os, re, socket, sys, time
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "lib"))
from expect import Expect
from screen import Screen

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "hpux11")
e = Expect(os.path.join(W, "ser.log"), os.path.join(W, "ser.in"), timeout=300)
hr = lambda t: (print("== " + t), sys.stdout.flush())

def send(s, pause=0.6):
    e.send(s)
    time.sleep(pause)

def screen():
    sc = Screen()
    sc.feed(e.raw())
    return sc

def wait_next(label="Next >", timeout=120):
    """Tab until the cursor is on the wizard button LABEL, then press it."""
    t0 = time.time()
    sc = screen()
    while time.time() - t0 < timeout:
        for r in range(sc.rows):
            line = "".join(sc.lines[r])
            if label in line and abs(line.find(label) - sc.c) <= 6 and r == sc.r:
                send("\\r")
                return
        send("\\t", 0.4)
        sc = screen()
    raise TimeoutError("install.py: could not focus %r" % label)

def mon(cmd):
    s = socket.socket(socket.AF_UNIX)
    s.connect(os.path.join(W, "mon.sock"))
    s.sendall((cmd + "\n").encode())
    time.sleep(0.4)
    s.close()

def cd_path(n):
    import shutil
    host = shutil.which(os.environ.get("VM_QEMU_BIN", "qemu-system-hppa")) is not None
    return os.path.join(W, "dl", "cd%d.iso" % n) if host else "/vm/dl/cd%d.iso" % n

hr("terminal type VT100")
e.wait(r"best matches your terminal", timeout=300)
send("2\\r")

hr("Install HP-UX, media only, guided")
e.wait(r"Install HP-UX", timeout=120)
send("\\r")
e.wait(r"Media only installation", timeout=120)
send("\\r")

hr("wizard: defaults, Next ... Finish")
e.wait(r"Select an overall system configuration", timeout=300)
for step in range(20):
    time.sleep(1.5)
    sc = screen()
    txt = sc.text()
    if "System Summary" in txt or "Finish" in txt:
        wait_next("Finish")
        break
    wait_next("Next >")
else:
    raise TimeoutError("install.py: wizard did not reach Finish")

hr("installing (about 95 minutes; swapping CDs when asked)")
pos = len(e.raw())
t0 = time.time()
while time.time() - t0 < 5400:
    d = open(os.path.join(W, "ser.log"), "rb").read().decode("latin1")
    m = re.search(r'Mission Critical OE: CD([2-4])" CD', d[pos:])
    if m:
        n = int(m.group(1))
        pos += m.end()
        print("== CD %d" % n)
        mon("change scsi0-cd2 " + cd_path(n))
        time.sleep(2)
        send("\\r")
        continue
    if re.search(r"Welcome to HP-UX!", d[pos:]) or "geocustoms" in d[pos:]:
        break
    if re.search(r"Console Login:", d[pos:]):
        break
    time.sleep(10)
else:
    raise TimeoutError("install.py: install did not finish")

hr("first boot set_parms")
try:
    e.wait(r"geocustom|graphical administration", timeout=180)
    send("n\\r")
except TimeoutError:
    pass
try:
    e.wait(r"Are you ready to link this system to a network\\?", timeout=300)
    send("n\\r")
    e.wait(r"Do you wish to continue\\?", timeout=120)
    send("y\\r")
    e.wait(r"host name|hostname", timeout=120)
    send("hpux11\\r")
    e.wait(r"Is this correct\\?", timeout=120)
    send("y\\r")
    e.wait(r"location", timeout=120)
    send("4\\r")
    e.wait(r"time zone", timeout=120)
    send("4\\r")
    e.wait(r"Is this correct\\?", timeout=120)
    send("y\\r")
    e.wait(r"The current system time is", timeout=120)
    e.wait(r"Is this correct\\?", timeout=120)
    send("y\\r")
    e.wait(r"root password", timeout=120)
    send("n\\r")
    e.wait(r"Press \\[Return\\] to continue", timeout=120)
    send("\\r")
except TimeoutError:
    pass

hr("login")
e.wait(r"Console Login:", timeout=600)
send("root\\r")
e.wait(r"\\n# ", timeout=180)
send("stty intr ^C; TERM=vt100; export TERM; stty rows 24 columns 250\\r")
e.wait(r"\\n# ", timeout=120)
print("install.py: HP-UX 11.11 installed on $W/disk.img")
