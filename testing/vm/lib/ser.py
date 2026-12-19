#!/usr/bin/env python3
"""ser.py SOCK LOG FIFO: hold a serial unix socket, log output, feed input.

Connects to QEMU's -serial unix:SOCK,server,nowait, appends what the guest
prints to LOG, and sends to the socket whatever is written to FIFO.  Both
LOG and FIFO live in the VM's work directory, so the scripts on the host
can read the console and type into it without a terminal.
"""
import os, select, socket, sys, time

if len(sys.argv) != 4:
    sys.exit("usage: ser.py SOCK LOG FIFO")
sock_path, log_path, fifo_path = sys.argv[1:]

s = None
for _ in range(250):
    try:
        s = socket.socket(socket.AF_UNIX)
        s.connect(sock_path)
        break
    except OSError:
        time.sleep(0.2)
if s is None:
    sys.exit("ser.py: cannot connect to %s" % sock_path)

if os.path.exists(fifo_path):
    os.unlink(fifo_path)
os.mkfifo(fifo_path)
k = os.open(fifo_path, os.O_RDWR | os.O_NONBLOCK)
log = open(log_path, "ab", 0)
while True:
    r, _, _ = select.select([s, k], [], [])
    if s in r:
        d = s.recv(4096)
        if not d:
            break
        log.write(d)
    if k in r:
        for b in os.read(k, 4096):
            s.send(bytes([b]))
            time.sleep(0.01)
