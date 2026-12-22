#!/usr/bin/env python3
"""vmcon.py: drive a guest whose console is the VGA text screen.

Some guests have no serial console at all (Minix 2.0.4 boots with tty00
unknown): the screen is read out of the VGA text buffer at 0xB8000 with
the QEMU monitor's pmemsave (the filename must be quoted, or the monitor
parses the leading slash as an expression), and text is typed on the
keyboard with sendkey.  A path without a leading slash is understood by
the monitor relative to QEMU's working directory, which is where the
podman container mounts WORKDIR (/vm); on the host pass the absolute
path.

Console(workdir) connects to workdir/mon.sock:
    screen()             the 25 screen lines, trailing spaces stripped
    key(name)            one sendkey
    typ(text)            type text (\\n is Enter)
    wait(pat, tmo)       poll screen() until re.search(pat, text)
    cmd(command, tmo)    type one shell command, wait for the #/*/$ prompt
"""
import os, re, shutil, socket, sys, time

K = {" ": "spc", "\n": "ret", "\r": "ret", "\t": "tab", "\x1b": "esc",
     "-": "minus", "=": "equal", "/": "slash", ".": "dot", ",": "comma",
     ";": "semicolon", "'": "apostrophe", "\\": "backslash",
     "`": "grave_accent", "[": "bracket_left", "]": "bracket_right"}
SH = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7",
      "*": "8", "(": "9", ")": "0", "_": "minus", "+": "equal", "?": "slash",
      ">": "dot", "<": "comma", ":": "semicolon", '"': "apostrophe",
      "|": "backslash", "~": "grave_accent", "{": "bracket_left",
      "}": "bracket_right"}
PROMPT = r"(?m)^[#*$] *$"


class Console:
    def __init__(self, work):
        self.work = work
        self.vga_out = os.path.join(work, "vga.bin")
        self.host = shutil.which(os.environ.get("VM_QEMU_BIN",
                                                "qemu-system-x86_64")) is not None
        self.mon_vga = self.vga_out if self.host else "/vm/vga.bin"
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(os.path.join(work, "mon.sock"))
        self.sock.settimeout(2)
        self.prompt_line = r"^[#*$] *$"   # Dell SVR4: r"^\S* # *$"
        time.sleep(0.2)
        self.drain()

    def mcmd(self, c):
        self.sock.sendall((c + "\n").encode())
        time.sleep(0.02)

    def drain(self):
        while True:
            try:
                if not self.sock.recv(65536):
                    break
            except OSError:
                break

    def key(self, k):
        self.mcmd("sendkey " + k)
        time.sleep(0.06)

    def typ(self, text):
        for ch in text:
            if ch in SH:
                self.key("shift-" + SH[ch])
            elif ch in K:
                self.key(K[ch])
            elif ch.isupper():
                self.key("shift-" + ch.lower())
            else:
                self.key(ch)

    def ret(self):
        self.key("ret")

    def io_in(self, port):
        """Read one byte from an I/O port through the monitor's `i`."""
        self.sock.settimeout(0.05)
        self.drain()
        self.sock.settimeout(2)
        self.sock.sendall(("i /b 0x%x\n" % port).encode())
        out = b""
        t0 = time.time()
        while b"(qemu)" not in out and time.time() - t0 < 1.0:
            try:
                out += self.sock.recv(65536)
            except OSError:
                pass
            time.sleep(0.02)
        m = re.search(rb"portb\[0x[0-9a-f]+\] = 0x([0-9a-f]+)", out)
        return int(m.group(1), 16) if m else 0

    def io_out(self, port, val):
        self.mcmd("o /b 0x%x 0x%x" % (port, val))

    def vga_start(self):
        """Byte offset of the visible window in VGA text memory.

        Minix's console scrolls by moving the CRTC start address, not by
        copying 0xB8000, so the screen has to be read from there.
        """
        self.io_out(0x3d4, 0x0c)
        hi = self.io_in(0x3d5)
        self.io_out(0x3d4, 0x0d)
        lo = self.io_in(0x3d5)
        return ((hi << 8) | lo) * 2

    def screen(self):
        self.mcmd('pmemsave 0xb8000 32768 "' + self.mon_vga + '"')
        time.sleep(0.25)
        self.drain()
        try:
            d = open(self.vga_out, "rb").read()
        except OSError:
            return ""
        if len(d) < 32768:
            return ""
        off = self.vga_start() % 32768
        d = (d + d)[off:off + 4000]
        out = []
        for r in range(25):
            row = d[r * 160:(r + 1) * 160]
            out.append("".join(chr(row[2 * i]) if 32 <= row[2 * i] < 127 else " "
                               for i in range(80)).rstrip())
        return "\n".join(out)

    def wait(self, pat, tmo=120):
        t0 = time.time()
        t = ""
        while time.time() - t0 < tmo:
            t = self.screen()
            if re.search(pat, t):
                return t
            time.sleep(0.4)
        print(t)
        sys.exit("vmcon: timeout waiting for %r on the screen" % pat)

    def cmd(self, command, tmo=180):
        """Type a shell command at the prompt, wait for the prompt again."""
        old = self.screen()
        self.typ(command)
        time.sleep(0.25)
        self.ret()
        t0 = time.time()
        while time.time() - t0 < tmo:
            time.sleep(0.5)
            t = self.screen()
            lines = [l for l in t.splitlines() if l.strip()]
            if t != old and lines and re.match(self.prompt_line, lines[-1]):
                return t
        print(t)
        sys.exit("vmcon: timeout running %r" % command)
