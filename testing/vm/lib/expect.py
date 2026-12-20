#!/usr/bin/env python3
"""expect.py LOG FIFO STEPS: drive a curses installer on a serial console.

A library and a small command line.  For installers whose menus are on a
serial line (NetBSD's sysinst, ...), where the output is a stream of
escape sequences: wait for text on the *screen* (screen.py), then type.

Each line of STEPS is one of

    wait REGEX        wait (up to $EXPECT_TIMEOUT, default 120 s) for REGEX
                      to match the terminal screen (Python regex, matched
                      over the whole screen text: use \\n between lines)
    wait-raw REGEX    the same against the raw output stream
    send TEXT         write TEXT to the console; \\r \\n \\t \\e \\\\ are
                      interpreted, the rest is literal
    sleep SECONDS
    dump              print the current screen
    # comment

Python: from expect import Expect; e = Expect(log, fifo); e.wait(pat);
e.send("b\\r"); e.dump().
"""
import os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screen import Screen

class Expect:
    def __init__(self, log_path, fifo_path, skip=0, timeout=120.0):
        self.log_path, self.fifo_path = log_path, fifo_path
        self.skip, self.timeout = skip, timeout

    def raw(self):
        try:
            return open(self.log_path, "rb").read()[self.skip:]
        except OSError:
            return b""

    def screen(self):
        return Screen().feed(self.raw()).text()

    def wait(self, pat, timeout=None, raw=False):
        t0 = time.time()
        while time.time() - t0 < (timeout or self.timeout):
            buf = self.raw()
            text = buf.decode("latin1") if raw else Screen().feed(buf).text()
            if re.search(pat, text):
                return text
            time.sleep(0.3)
        print(Screen().feed(self.raw()).text())
        raise TimeoutError("expect: timeout waiting for %r on the %s"
                           % (pat, "raw output" if raw else "screen"))

    def send(self, text):
        s = text.encode("latin1").decode("unicode_escape")
        with open(self.fifo_path, "wb") as f:
            f.write(s.encode("latin1"))
        time.sleep(0.3)

    def dump(self):
        print(self.screen())

def run_steps(e, steps_path):
    for line in open(steps_path):
        line = line.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        op, _, arg = line.partition(" ")
        try:
            if op == "wait":
                e.wait(arg)
            elif op == "wait-raw":
                e.wait(arg, raw=True)
            elif op == "send":
                e.send(arg)
            elif op == "sleep":
                time.sleep(float(arg))
            elif op == "dump":
                e.dump()
            else:
                sys.exit("expect.py: bad step %r" % line)
        except TimeoutError as ex:
            sys.exit(str(ex))

def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    e = Expect(argv[1], argv[2],
               skip=int(os.environ.get("EXPECT_SKIP", "0")),
               timeout=float(os.environ.get("EXPECT_TIMEOUT", "120")))
    run_steps(e, argv[3])

if __name__ == "__main__":
    main(sys.argv)
