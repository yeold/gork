#!/usr/bin/env python3
"""console.py 'COMMAND' [TIMEOUT]: run one shell command on the Minix 2
console (VGA) and print the screen when the prompt is back.

The console is VGA text only (no serial getty): lib/vmcon.py reads the
screen (pmemsave of 0xB8000) and types with sendkey.  Run it from the
host while QEMU is up and a root shell is at the "# " prompt (up.sh
leaves it there).  Exit status 0 when the prompt came back in time, 1
on timeout; the last screen is printed either way.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from vmcon import Console

if len(sys.argv) < 2:
    sys.exit(__doc__)
W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "minix2")
command = sys.argv[1]
if command == "halt":
    c = Console(W)
    c.cmd("sync", 60)
    # the full shutdown writes the clean-shutdown record, so the next boot
    # does not fsck (and ask questions no script answers); halt does not
    c.typ("/usr/bin/shutdown -h"); c.ret()
    time.sleep(8)
    print(c.screen())
    sys.exit(0)
t = Console(W).cmd(command, float(sys.argv[2]) if len(sys.argv) > 2 else 300.0)
print(t)
