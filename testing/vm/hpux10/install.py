#!/usr/bin/env python3
"""install.py: install HP-UX 10.20 on $W/disk.img over the serial console.

Run after `testing/vm/hpux10/up.sh i` (which creates a blank 2 GB disk and
boots the 1998 install-and-core CD).  Drives the text installer over the
raw serial stream: VT100, no networking at install (the first-boot
questions do the network: 10.0.2.15, gateway 10.0.2.2), the standard
whole-disk non-LVM layout (root 1536 MB, swap 512 MB), the default CDE
software selection, then answers HP-UX's first-boot set_parms questions
(hostname hpux10, MET-1METDST, root with no password) and logs in.
"""
import os, re, sys, time

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "hpux10")
LOG, FIFO = W + "/ser.log", W + "/ser.in"
pos = 0

def hr(t):
    print("== " + t)
    sys.stdout.flush()

def wait(pat, tmo=600):
    """Wait for PAT in the output after the last match; advance past it."""
    global pos
    t0 = time.time()
    d = ""
    while time.time() - t0 < tmo:
        try:
            d = open(LOG, "rb").read().decode("latin1")
        except OSError:
            d = ""
        m = re.search(pat, d[pos:])
        if m:
            pos += m.end()
            return m.group(0)
        time.sleep(0.3)
    raise TimeoutError("install.py: timeout waiting for %r\n%s" % (pat, d[-1200:]))

def send(s, pause=0.5):
    with open(FIFO, "wb") as f:
        f.write(s.encode("latin1"))
    time.sleep(pause)

hr("terminal type VT100")
wait(r"best matches your terminal", 300)
send("2\r")

hr("warning, welcome, no network at install")
wait(r"Press any key to continue")
send("\r")
wait(r"Welcome to the HP-UX installation")
send("\r")
wait(r"Would you like to enable networking now")
send("n\r")

hr("whole-disk non-LVM, default basic configuration")
wait(r"Select Whole-System Configuration")
send("\r")
wait(r"View/Modify Basic Configuration")
send("\r")            # Primary Swap Size: open the menu
time.sleep(1)
send("\r")            # keep 512 MB
for _ in range(6):    # six fields, then OK
    send("\t", 0.4)
send("\r")
wait(r"Enter SD-UX swinstall information")
send("\r")            # the interact field: open the menu (No is listed first)
time.sleep(1)
send("\r")            # No
send("\t", 0.4)
send("\r")            # OK

hr("installing (about 30 minutes)")
wait(r"Starting system configuration")

hr("first boot set_parms")
wait(r"Welcome to HP-UX!", 5400)
wait(r"Are you ready to link this system to a network\?")
send("y\r")
wait(r"Do you wish to continue\?")
send("y\r")
wait(r"Enter the system name")
send("hpux10\r")
wait(r"Is this correct\?")
send("y\r")
wait(r"Enter the number for your location")
send("4\r")
wait(r"Enter the number for your time zone")
send("4\r")
wait(r"Middle European")
wait(r"Is this correct\?")
send("y\r")
wait(r"The current system time is")
wait(r"Is this correct\?")
send("y\r")
wait(r"Do you want to set the root password")
send("n\r")
wait(r"Enter your IP address")
send("10.0.2.15\r")
wait(r"Is this correct\?")
send("y\r")
wait(r"Do you want to configure these additional network parameters\?")
send("y\r")
wait(r"Do you wish to specify this information\?")
send("y\r")
wait(r"Enter the new subnetwork mask")
send("255.255.255.0\r")
wait(r"Enter the gateway host name")
send("gateway\r")
wait(r"Enter the gateway IP address")
send("10.0.2.2\r")
wait(r"Are the parameters above correct\?")
send("y\r")
wait(r"Domain Name System \(DNS\)")
wait(r"Do you wish to specify this information\?")
send("n\r")
wait(r"Do you wish to specify NIS client information\?")
send("n\r")
wait(r"Please enter a letter choice")
send("s\r")
wait(r"You have chosen to skip this configuration step")
wait(r"is that correct\?")
send("y\r")
wait(r"Press \[Return\] to continue")
send("\r")

hr("login")
wait(r"Console Login:", 600)
send("root\r")
wait(r"\n# ", 180)
send("stty intr ^C; TERM=vt100; export TERM; stty rows 24 columns 80\r")
wait(r"\n# ", 120)
print("install.py: HP-UX 10.20 installed on $W/disk.img")
