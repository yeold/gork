#!/usr/bin/env python3
"""install.py WORKDIR: drive the Plan 9 4e installer over the serial console.

The VM is booted by up.sh with the boot CD (plan9-serial.iso) as sdD0, the
distribution ISO (plan9-dist.iso, repacked in Plan 9's mk9660 format) as
sdD1 and a blank plan9.img as sdC0.  Every answer is the default except the
disk, the distribution disk and the archives directory; bootsetup is told
to make the Plan 9 partition bootable and finish halts the installer.
"""
import os
import re
import sys
import time

W = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
    "plan9-4e")
LOG = os.path.join(W, "ser.log")
FIFO = os.path.join(W, "ser.in")


class Con:
    def __init__(self):
        self.pos = 0

    def _read(self):
        with open(LOG, "rb") as f:
            f.seek(self.pos)
            b = f.read()
        self.pos += len(b)
        return b.decode("latin1").replace("\r", "")

    def send(self, s):
        time.sleep(0.3)
        with open(FIFO, "wb") as f:
            f.write((s + "\r").encode())

    def wait(self, pat, tmo=300):
        rx = re.compile(pat)
        t0 = time.time()
        buf = ""
        while time.time() - t0 < tmo:
            buf += self._read()
            m = rx.search(buf)
            if m:
                self.pos -= len(buf[m.end():].encode("latin1"))
                return buf
            time.sleep(0.3)
        sys.stdout.write(buf[-4000:])
        raise SystemExit("timeout waiting for %r" % pat)

    def step(self, pat, ans, tmo=300):
        self.wait(pat, tmo)
        print("<-", pat, "=>", repr(ans), flush=True)
        self.send(ans)


def main():
    c = Con()
    c.step(r"Selection: *$", "1")
    c.step(r"use DMA for ide drives\[yes\]: *$", "")
    c.step(r"mouseport is .*\[ps2\]: *$", "")
    c.step(r"vgasize \[640x480x8\]: *$", "")
    c.step(r"monitor is \[xga\]: *$", "")
    c.step(r"\n% *$", "inst/textonly")
    c.step(r"Task to do \[configfs\]: *$", "")
    c.step(r"File system \(fossil, fossil\+venti\)\[fossil\]: *$", "")
    c.step(r"Task to do \[partdisk\]: *$", "")
    c.step(r"Disk to partition \([^)]*\)\[no default\]: *$", "sdC0")
    c.step(r"Install mbr \(y, n\)\[no default\]: *$", "y")
    c.step(r">>> *$", "w")
    c.step(r">>> *$", "q")
    c.step(r"Task to do \[prepdisk\]: *$", "")
    c.step(r"Plan 9 partition to subdivide \([^)]*\)\[[^)]*\]: *$", "")
    c.step(r">>> *$", "w")
    c.step(r">>> *$", "q")
    c.step(r"Task to do \[fmtfossil\]: *$", "")
    c.step(r"Fossil partition to format \([^)]*\)\[[^)]*\]: *$", "")
    c.step(r"Task to do \[mountfs\]: *$", "")
    c.step(r"Fossil partition \([^)]*\)\[[^)]*\]: *$", "")
    c.step(r"Task to do \[configdist\]: *$", "")
    c.step(r"Distribution is from \(local, net\)\[local\]: *$", "")
    c.step(r"Task to do \[mountdist\]: *$", "")
    c.step(r"Distribution disk \[no default\]: *$", "/dev/sdD1/data")
    c.step(r"Location of archives \[browse\]: *$", "/")
    # copydist copies the 300 MB distribution into fossil: ~25 min under TCG
    c.step(r"Task to do \[copydist\]: *$", "")
    c.step(r"Task to do \[bootsetup\]: *$", "", 3600)
    c.step(r"Enable boot method \([^)]*\)\[no default\]: *$", "plan9")
    c.step(r"Task to do \[finish\]: *$", "")
    c.wait(r"Congratulations; you've completed the install", 300)
    print("install complete", flush=True)


if __name__ == "__main__":
    main()
