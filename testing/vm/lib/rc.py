#!/usr/bin/env python3
"""rc.py LOG FIFO 'COMMAND' [TIMEOUT]: run one rc line on a serial console.

Writes COMMAND, then a marker echo, to FIFO; reads LOG from where it was
and prints what came out of the guest up to the marker; exits 0 when the
line's rc status is 0, 1 when it is not, 2 on timeout.  For 9front the
guest is at an rc prompt on its serial console with ser.py logging it
(up.sh); COMMAND to keep to one line, short, with single quotes only (rc
has no double quotes).
"""
import os, re, sys, time

if len(sys.argv) < 3:
    sys.exit(__doc__)
log_path, fifo_path, cmd = sys.argv[1], sys.argv[2], sys.argv[3]
tmo = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0

tag = "@@E%d@@" % int(time.time() * 1000 % 1000000)
start = os.path.getsize(log_path) if os.path.exists(log_path) else 0
with open(fifo_path, "wb") as f:
    # the quotes break up the marker in the echo of our own input
    f.write((cmd + "; echo " + tag[:3] + "''" + tag[3:] + " $status\r").encode())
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
        sys.exit(0 if m.group(1) in ("", "''") else 1)
sys.stdout.write(b + "\n[TIMEOUT]\n")
sys.exit(2)
