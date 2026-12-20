#!/usr/bin/env python3
"""sh.py LOG FIFO 'COMMAND' [TIMEOUT]: run one shell command on a serial console.

Writes COMMAND, then a marker echo, to FIFO; reads LOG from where it was
and prints what came out of the guest up to the marker; exits 0 when the
command's exit status is 0, 1 when it is not, 2 on timeout.  For a guest
whose serial console is an sh or bash as root (Debian m68k, NetBSD, ...),
with ser.py logging it.  The quotes in the marker keep the echo of our own
typed line from matching it.
"""
import os, re, sys, time

if len(sys.argv) < 3:
    sys.exit(__doc__)
log_path, fifo_path, cmd = sys.argv[1], sys.argv[2], sys.argv[3]
tmo = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0

tag = "@@E%d@@" % int(time.time() * 1000 % 1000000)
start = os.path.getsize(log_path) if os.path.exists(log_path) else 0
try:
    fd = os.open(fifo_path, os.O_WRONLY | os.O_NONBLOCK)
except OSError:
    sys.stderr.write("sh.py: no reader on %s: is the VM running?\n" % fifo_path)
    sys.exit(2)
with os.fdopen(fd, "wb") as f:
    f.write((cmd + "; echo " + tag[:3] + "''" + tag[3:] + " $?\r").encode())
t0 = time.time()
b = ""
while time.time() - t0 < tmo:
    time.sleep(0.3)
    with open(log_path, "rb") as f:
        f.seek(start)
        b = f.read().decode("latin1").replace("\r", "")
    m = re.search(re.escape(tag) + r" ?(\S*)", b)
    if m:
        out = b[:m.start()]
        out = out.split("\n", 1)[1] if "\n" in out else ""
        sys.stdout.write(out)
        st = m.group(1)
        sys.exit(0 if st in ("", "''", "0") else 1)
sys.stdout.write(b + "\n[TIMEOUT]\n")
sys.exit(2)
