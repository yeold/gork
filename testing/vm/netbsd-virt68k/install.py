#!/usr/bin/env python3
"""install.py [WORKDIR]: install NetBSD 11.0 on the virt68k VM (sysinst).

Run after `up.sh i` has booted the install ramdisk (which also starts the
HTTP server): drives sysinst's menus on the serial console to a complete
installation, then exits; `up.sh` (without i) boots the installed system.

The choices, printed here so they can be changed: English; install to
disk ld0, default partitions (a whole-disk FFS root and a small swap);
custom sets -- Kernel (GENERIC), Base, /etc, Compiler tools, Miscellaneous
and Text processing, no kernel modules, no GPU firmware, no manuals, no
X11; fetch over HTTP from 10.0.2.2:8000 (the host, where ../fetch.sh's
sets wait in xfer/sets), base directory empty, set directory /sets; root
password gork123; sshd enabled.  No user account: the scripts come in as
root on the serial console.
"""
import os, sys, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "lib"))
from expect import Expect

work = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
    "netbsd-virt68k")
e = Expect(os.path.join(work, "ser.log"), os.path.join(work, "ser.in"),
           timeout=float(os.environ.get("EXPECT_TIMEOUT", "120")))

def wait(pat, timeout=None):
    e.wait(pat, timeout=timeout)

def send(s):
    e.send(s)

def key(k, pat, timeout=None):
    """Press the menu letter K, then Enter, and wait for PAT."""
    send(k)
    send("\\r")
    wait(pat, timeout=timeout)

# language, then main menu: Install NetBSD to hard disk
wait("Installation messages in English")
key("a", "Install NetBSD to hard disk")
key("a", "Shall we continue")
# "Shall we continue?" -- the default is No, choose Yes
key("b", "do you want to install NetBSD")
send("\\r")                                  # ld0
wait("What would you like to do")
key("b", "disklabel partitions")             # default partition sizes
wait("Partition sizes ok")
send("\\r")                                  # x: sizes ok
wait("Shall we continue")
key("b", "Select your distribution")
key("d", "distribution sets")                # custom installation
wait(r"Kernel \(GENERIC\)")
# toggles: off: modules (b), GPU firmware (g); on: compiler (e), misc (j),
# text (m).  Each letter moves the highlight, Enter toggles it.
for k, pat in (("b", r"b: Kernel modules\s+No"),
               ("e", r"e: Compiler tools\s+Yes"),
               ("g", r"g: Graphics driver firmware\s+No"),
               ("j", r"j: Miscellaneous\s+Yes"),
               ("m", r"m: Text processing tools\s+Yes")):
    send(k)
    send("\\r")
    wait(pat)
key("x", "Install from")
key("c", "Available interfaces")             # HTTP
send("\\r")                                  # vioif0
wait("Network media type")
send("\\r")                                  # autoconfigure
wait("Perform autoconfiguration")
send("\\r")                                  # DHCP
wait("Your host name")
send("netbsd\\r")
wait("Your DNS domain")
send("\\r")
wait("Are they OK")
send("\\r")
wait("http site")
# HTTP site: host 10.0.2.2:8000 (host:port goes in the Host field), base
# directory empty, set directory /sets; ^U clears the field in the dialog
for k, label, value in (("a", "Host", "10.0.2.2:8000"),
                        ("b", "Base directory", ""),
                        ("c", "Binary set directory", "/sets")):
    send(k)
    send("\\r")
    wait(r"\|" + label)
    send("\\x15" + value + "\\r")
    time.sleep(0.5)
wait(r"c: Binary set directory\s+/sets")
# download, unpack, then the post-install question about the network
key("x", "Is the network information", timeout=900)
send("\\r")
wait("Hit enter to continue")
send("\\r")
wait("New password")
send("gork123\\r")
wait("Retype new password")
send("gork123\\r")
wait("Finished configuring")
key("g", r"g: Enable sshd.*YES")             # sshd on
key("x", "Hit enter to continue")
wait(r"installation of NetBSD-11.0 is now complete")
send("\\r")                               # back to the main menu
print("installed")
