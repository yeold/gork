#!/usr/bin/env python3
"""console.py CMD [SECONDS]: type one command on the OS/2 Warp VM's VGA text
console (the text-mode CMD.EXE boot), wait for the [C:\\...] prompt again
and print what the screen showed.

The OS/2 prompt is `[C:\\]` (or `[C:\\DIR]`), so lib/vmcon.Console's
prompt_line is replaced.  CMD.EXE drops keys now and then under QEMU:
the command is retyped until its whole echo shows on the input line,
Enter is resent when the screen does not react (a dropped Enter is the
usual reason a command seems to hang), and a command whose echo is wrong
is cleared with backspace and typed again.
"""
import os, re, sys, time
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "lib"))
from vmcon import Console

W = os.environ.get("GORK_VM_OS2W3") or os.path.join(
    os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")), "os2w3")


class Os2(Console):
    def __init__(self, work=W):
        Console.__init__(self, work)
        self.prompt_line = r"^\[C:[^\]]*\] *$"
        self.fast = False

    def key(self, k):
        self.mcmd("sendkey " + k)
        time.sleep(0.02 if self.fast else 0.05)

    def echo(self, text):
        """The text after the last [C:...] prompt line, wrapped lines joined."""
        ls = text.splitlines()
        for i in range(len(ls) - 1, -1, -1):
            if ls[i].startswith("[C:"):
                j = ls[i].find("]")
                if j < 0:
                    return ""
                return ls[i][j + 1:] + "".join(ls[i + 1:])
        return ""

    def type_line(self, command):
        for attempt in range(8):
            self.typ(command)
            time.sleep(0.25)
            if command in self.echo(self.screen()):
                return
            for _ in range(len(command) + 8):
                self.key("backspace")
            time.sleep(0.2)
        sys.exit("console: could not type %r" % command)

    def cmd(self, command, tmo=180):
        """Type one line, press Enter, wait for the prompt again."""
        old = self.screen()
        self.type_line(command)
        last = self.screen()
        last_change = time.time()
        retries = 0
        self.ret()
        t0 = time.time()
        t = last
        while time.time() - t0 < tmo:
            time.sleep(0.5)
            t = self.screen()
            if t != last:
                last = t
                last_change = time.time()
                lines = [l for l in t.splitlines() if l.strip()]
                if lines and re.match(self.prompt_line, lines[-1]) \
                        and t != old:
                    return t
            elif time.time() - last_change > 2.5 and retries < 8:
                # Enter was dropped: the echo is still sitting on the line
                retries += 1
                self.ret()
                last_change = time.time()
        print(t)
        sys.exit("console: timeout running %r" % command)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    c = Os2()
    if sys.argv[1] == "--screen":
        print(c.screen())
    else:
        print(c.cmd(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 180))
