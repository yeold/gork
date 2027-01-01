#!/usr/bin/env python3
"""Drive gork's TUI on the Plan 9 4th edition VM's serial console.

Usage:  GORK_VM=~/cache-dir python3 testing/vm/plan9-4e/tuitest.py

Expects the VM up.sh booted (term% rc prompt on the serial socket), the
tree built by provision.sh into /usr/glenda/w (gork and fakeapi), and no
other run.  Starts the fake API in the guest, runs gork under ape/psh
with HOME in /usr/glenda/w/home (so .gork.conf gives it the loopback
relay), answers the trust prompt, types one message and /quit.  The
console is a VT100 to screen.py, and the TUI's ANSI frames are read as
the screen text.  Prints "ok:" and exits 0 when the trust prompt, the
"Enter send" hint and the fake's PONG all appeared, 1 otherwise.
"""
import os, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
lib = os.path.join(here, "..", "lib")
sys.path.insert(0, lib)
from expect import Expect

W = os.path.join(os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
                 "plan9-4e")
LOG, FIFO = os.path.join(W, "ser.log"), os.path.join(W, "ser.in")


def rc(cmd, timeout=60):
    r = subprocess.run([sys.executable, os.path.join(lib, "rc.py"),
                        LOG, FIFO, cmd, str(timeout)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("rc failed (%s): %s\n%s%s" % (r.returncode, cmd,
                                               r.stdout, r.stderr))


# Plan 9 4e's APE fork keeps the note group, so writing a note through
# /proc/pid/note would hit this shell too; "kill" in ctl kills one process.
# The APE fakeapi comes up as a parent and a child, both need it.
CLEAN = ("for(p in `{ps | awk '$NF==\"fakeapi\"{print $2}'}) "
         "echo kill > /proc/$p/ctl; echo CLEANOK")


def main():
    rc(CLEAN)
    rc("cd /usr/glenda/w; mkdir -p home; "
       "echo 'relay = 127.0.0.1:8099' > home/.gork.conf; "
       "echo 'api_key = x' >> home/.gork.conf; "
       "echo 'model = test' >> home/.gork.conf; "
       "chmod 600 home/.gork.conf; rm -rf home/.gork; "
       "cd /usr/glenda/w; ./fakeapi >[2]/dev/null & echo started")
    # Only output after the setup command belongs to this run: the log
    # still holds the boot and every earlier check on the same VM.
    e = Expect(LOG, FIFO, skip=os.path.getsize(LOG), timeout=60)
    e.send("ape/psh -c 'cd /usr/glenda/w && HOME=/usr/glenda/w/home "
           "TERM=vt100 ./gork'; echo TUIDONE\r")
    e.wait(r"Trust this directory\?", raw=True)
    e.send("y\r")
    e.wait("Enter send", raw=True)
    e.send("hi\r")
    e.wait("PONG", raw=True)
    e.send("/quit\r")
    e.wait("TUIDONE", raw=True)
    rc(CLEAN)
    print("ok: the TUI starts, takes a message and answers in the pane")
    print("ok: /quit returns to the shell")


if __name__ == "__main__":
    main()
