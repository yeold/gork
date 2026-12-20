#!/usr/bin/env python3
"""install.py: SunOS 4.1.4 suninstall over the serial console.

Run after `testing/vm/sunos4/up.sh i` has booted the CD installer to its
first question.  Drives the miniroot install, the format programme, the
suninstall forms (host, disk, software, choice all), waits for the install
to finish, then mounts the new root and /usr in the miniroot and disables
rpc.lockd (its console spam once the installed system boots makes the
serial shell unusable).  The installed disk is then booted by `up.sh`.

    testing/vm/sunos4/up.sh i
    testing/vm/sunos4/install.py
"""
import os, re, sys, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "lib"))
from expect import Expect

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "sunos4")
log = os.path.join(W, "ser.log")
fifo = os.path.join(W, "ser.in")
e = Expect(log, fifo, timeout=float(os.environ.get("EXPECT_TIMEOUT", "180")))

def send(s, wait=0.4):
    e.send(s)
    time.sleep(wait)

def wait(pat, raw=True, timeout=None):
    return e.wait(pat, timeout=timeout, raw=raw)

def wait_raw_end(pat, timeout=None):
    """Wait for pat at the end of the raw log (so old output cannot match)."""
    t0 = time.time()
    tmo = timeout or e.timeout
    while time.time() - t0 < tmo:
        buf = e.raw().decode("latin1")
        if re.search(pat, buf):
            return buf
        time.sleep(0.5)
    sys.exit("install.py: timeout waiting for %r at end" % pat)

def hr(title):
    print("== " + title)
    sys.stdout.flush()

# --- miniroot install and format -------------------------------------------
hr("miniroot")
wait(r"Enter a 1 or 2:")
send("1\r")
wait(r"Enter a 1, 2, or 3:")
send("1\r")
wait(r"format>")
send("type\r")
wait(r"Specify disk type")
send("13\r")
wait(r"format>")
send("label\r")
wait(r"Ready to label disk, continue\?")
send("y\r")
wait(r"format>")
send("quit\r")
wait(r"Enter a 1 or 2:")
send("1\r")
wait_raw_end(r"\n# ?$", timeout=600)

# --- suninstall ------------------------------------------------------------
hr("suninstall")
send("suninstall\r")
wait(r"(?s)Your choice \(or Q to quit\)\s*>>\s*$")
send("2\r")
wait(r"(?s)Select your terminal type:.*?>>\s*$")
send("4\r")
wait(r"(?s)Enter the terminal type.*?>>\s*$")
send("vt100\r")
wait(r"(?s)local time zone.*?>>\s*$")
send("US/Pacific\r")
wait(r"(?s)\[y/n\]\s*>>\s*$")
send("y\r")
wait(r"MAIN MENU")
time.sleep(0.5)
send("x")                # assign host information

# host form: the first field (Name) is active
wait(r"HOST FORM")
time.sleep(1)
send("\b" * 6 + "sunos\r")
wait(r"Name : sunos", raw=False)
send("\x0e")             # Type -> Ethernet Interface
time.sleep(0.3)
send(" x")               # space moves to [le0], x selects it -> Internet Address
wait(r"Internet Address")
time.sleep(0.3)
send("\b" * 11 + "10.0.2.15\r")
wait(r"Internet Address   : 10\.0\.2\.15", raw=False)
send("\x0e\x0e")         # NIS -> Reboot -> finished
time.sleep(0.4)
send("y\r")
wait(r"assign disk information")

# disk form
send("x")
wait(r"DISK FORM")
time.sleep(1)
send("x")                # select sd0
wait(r"Disk Label")
send("x")                # [default]
wait(r"Ok to use this partition table")
for _ in range(40):
    time.sleep(0.35)
    tail = e.raw()[-400:]
    if b"\x1b[7mOk to use" in tail:
        break
    send("\x0e", 0.1)
else:
    sys.exit("install.py: disk table question never highlighted")
send("y\r")
wait(r"Are you finished with this form")
send("y\r")
wait(r"assign software information")
send("x")
wait(r"SOFTWARE FORM")
time.sleep(1)
send("x")                # add new release
wait(r"Press <return> to continue")
send("\r")
wait(r"read the table of contents")
send(" " * 7 + "x")      # Media Device: st0 -> sr0
wait(r"Media Location")
time.sleep(0.4)
send("x")                # [local]
wait(r"Ok to use these values to read the table of contents")
time.sleep(0.3)
send("y\r")
wait(r"Is this ok\?")
time.sleep(0.3)
send("y\r")
wait(r"Ok to use these values to select Software Categories")
time.sleep(0.4)
send("x")                # [all]
time.sleep(0.4)
send("\x0e\x0e")         # Executables -> Kernel -> Ok question
time.sleep(0.5)
send("y\r")

# media file pages until the architecture question
t0 = time.time()
while time.time() - t0 < 600:
    time.sleep(0.7)
    tail = e.raw()[-400:]
    if b"\x1b[7mOk to use this architecture configuration" in tail:
        send("y\r")
        break
    if b"Press <return> to continue" in tail:
        send("\r")
else:
    sys.exit("install.py: architecture question never appeared")
wait(r"Are you finished with this form")
time.sleep(0.4)
send("y\r")
wait(r"start the installation")
time.sleep(0.5)
send("x")

# --- wait for the copy -----------------------------------------------------
hr("install software")
wait(r"System installation completed", timeout=1800)
wait_raw_end(r"\n# ?$", timeout=120)

# --- disable rpc.lockd on the installed root before the first disk boot ---
hr("disable rpc.lockd")
def sh(cmd, timeout=120):
    tag = "@@I%d@@" % int(time.time() * 1000 % 1000000)
    start = len(e.raw())
    send(cmd + "; echo " + tag[:3] + "''" + tag[3:] + " $?\r")
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.3)
        buf = e.raw()[start:].decode("latin1")
        m = re.search(re.escape(tag) + r" ?(\S*)", buf)
        if m:
            return buf[:m.start()], m.group(1)
    sys.exit("install.py: command timed out: " + cmd)

for c in ["mkdir /mnt",
          "/etc/mount /dev/sd0a /mnt",
          "/etc/mount /dev/sd0g /mnt/usr",
          "mv /mnt/usr/etc/rpc.lockd /mnt/usr/etc/rpc.lockd.off",
          "/etc/umount /mnt/usr",
          "/etc/umount /mnt",
          "sync"]:
    out, st = sh(c)
    if st not in ("0", "''", ""):
        sys.exit("install.py: %s failed (%s): %s" % (c, st, out))

print("install complete")
