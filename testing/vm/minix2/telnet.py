#!/usr/bin/env python3
"""telnet.py HOST PORT 'COMMAND' [TIMEOUT]: run one shell command on the
Minix 2 guest and print its output.

provision.sh has the guest's tcpd run /bin/sh on the raw TCP socket
(`tcpd echo /bin/sh&`: echo is 7/tcp in the image's /etc/services, and
tcpd hands the accepted socket to the program as stdin and stdout), and
QEMU forwards host 2323 to port 7.  So this is a plain Bourne shell with
no login, pty or telnet negotiation: in.telnetd hangs in gethostbyaddr()
on this image (no nameserver answers the reverse lookup).  The shell's
stderr still goes to the VGA console, which cannot be read back, so
COMMAND is prefixed with `exec 2>&1;` to bring errors onto the socket.

Writes COMMAND, then a marker echo, and prints what came out up to the
marker.  Exit status: the command's; 2 when the connection failed; 3 on
timeout (the marker never came).

In podman mode it runs inside the QEMU container (podman exec), where
the forwarded port is 127.0.0.1:PORT as seen by QEMU.
"""
import re, socket, sys, time

if len(sys.argv) < 4:
    sys.exit(__doc__)
host, port, command = sys.argv[1], int(sys.argv[2]), sys.argv[3]
tmo = float(sys.argv[4]) if len(sys.argv) > 4 else 120.0

tag = "@@E%d@@" % (int(time.time() * 1000) % 1000000)
try:
    s = socket.create_connection((host, port), timeout=15)
except OSError as e:
    sys.stderr.write("telnet.py: %s\n" % e)
    sys.exit(2)
s.settimeout(tmo)
# the marker is split with '' in what is typed, so the command text can
# never match the marker it prints
# LF only: the raw shell reads lines the way sh does and would keep a CR,
# turning the last word of the command (often a file name) into "word\r".
s.sendall(b"exec 2>&1; " + command.encode() + b"\necho " +
          tag[:3].encode() + b"''" + tag[3:].encode() + b" $?\n")
buf = b""
t0 = time.time()
m = None
while time.time() - t0 < tmo:
    try:
        d = s.recv(65536)
    except socket.timeout:
        break
    if not d:
        break
    buf += d
    text = buf.decode("latin1").replace("\r\n", "\n").replace("\r", "")
    m = re.search(re.escape(tag) + r" ?(\S*)", text)
    if m:
        break
text = buf.decode("latin1").replace("\r\n", "\n").replace("\r", "")
if not m:
    sys.stdout.write(text + "\n[TIMEOUT]\n")
    sys.exit(3)
sys.stdout.write(text[:m.start()])
sys.exit(0 if m.group(1) in ("", "'", "0") else 1)
