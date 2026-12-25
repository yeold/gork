#!/usr/bin/env python3
"""console.py 'COMMAND' [TIMEOUT]: run one shell command on the QNX 6 text
console (VGA) and print the screen when the prompt is back.

The console is VGA text only: lib/vmcon.py reads the screen (pmemsave of
0xB8000 at the CRTC start address) and types with sendkey.  Run it while
QEMU is up and the guest is logged in as root at a `#` prompt (up.sh
leaves it there).  Exit status 0 when the prompt came back in time, 1 on
timeout.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from vmcon import Console
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if len(sys.argv) < 2:
    sys.exit(__doc__)
W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "qnx6")
c = Console(W)
tmo = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
print(c.cmd(sys.argv[1], tmo))
