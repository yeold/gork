#!/usr/bin/env python3
"""screen.py [ROWS COLS] < LOG: what a VT100-style terminal shows.

Reads the raw serial log (escape sequences and all) from stdin and prints
the final 80x24 screen, the way a terminal emulator would; also usable as
a module (Screen().feed(bytes).text()).  Enough of ANSI for curses
programs (sysinst, installers): CUP, ED, EL, ECH, CUU/CUD/CUF/CUB, CR,
LF, BS, the DEC special graphics character set (drawn as ASCII), SGR
ignored.
"""
import re, sys

class Screen:
    def __init__(self, rows=24, cols=80):
        self.rows, self.cols = rows, cols
        self.lines = [[" "] * cols for _ in range(rows)]
        self.r = self.c = 0
        self.graphics = False   # ESC ( 0 : DEC special graphics

    def feed(self, data):
        if isinstance(data, bytes):
            data = data.decode("latin1")
        i, n = 0, len(data)
        while i < n:
            ch = data[i]
            if ch == "\x1b":
                m = re.match(r"\x1b\[([0-9;?]*)([A-Za-z@`])", data[i:])
                if m:
                    self.csi(m.group(1), m.group(2))
                    i += len(m.group(0))
                    continue
                m = re.match(r"\x1b\(([0-9A-Za-z])", data[i:])
                if m:
                    self.graphics = m.group(1) == "0"
                    i += len(m.group(0))
                    continue
                if i + 1 < n:
                    i += 2
                else:
                    break
                continue
            if ch == "\r":
                self.c = 0
            elif ch == "\n":
                self.r = min(self.r + 1, self.rows - 1)
            elif ch == "\b":
                self.c = max(self.c - 1, 0)
            elif ch == "\t":
                self.c = min((self.c // 8 + 1) * 8, self.cols - 1)
            elif ch == "\x0e" or ch == "\x0f" or ch == "\x00":
                pass
            elif ch >= " ":
                if self.r < self.rows and self.c < self.cols:
                    self.lines[self.r][self.c] = self.trans(ch)
                self.c += 1
            i += 1
        return self

    def trans(self, ch):
        if not self.graphics:
            return ch
        return {"l": "+", "k": "+", "m": "+", "j": "+", "q": "-", "x": "|",
                "t": "+", "u": "+", "w": "+", "v": "+", "a": "#", "~": "o",
                "f": "'", "g": "#", "o": "\"", "p": "+", "r": "+", "n": "+",
                "s": "+", "`": "+", "c": "+", "e": "+", "h": "#", "i": "#",
                "y": "<=", "z": ">=", "{": "pi", "|": "!=", "}": "f",
                }.get(ch, ch)

    def csi(self, params, final):
        if final == "H" or final == "f":
            a = (params or "1;1").split(";")
            r = int(a[0]) if a[0] else 1
            c = int(a[1]) if len(a) > 1 and a[1] else 1
            self.r = max(0, min(self.rows - 1, r - 1))
            self.c = max(0, min(self.cols - 1, c - 1))
        elif final == "K":
            p = params or "0"
            if p == "0":
                for c in range(self.c, self.cols):
                    self.lines[self.r][c] = " "
            elif p == "1":
                for c in range(0, self.c + 1):
                    self.lines[self.r][c] = " "
            elif p == "2":
                self.lines[self.r] = [" "] * self.cols
        elif final == "J":
            p = params or "0"
            if p in ("2", "3"):
                self.lines = [[" "] * self.cols for _ in range(self.rows)]
            elif p == "0":
                for c in range(self.c, self.cols):
                    self.lines[self.r][c] = " "
                for r in range(self.r + 1, self.rows):
                    self.lines[r] = [" "] * self.cols
            elif p == "1":
                for r in range(0, self.r):
                    self.lines[r] = [" "] * self.cols
                for c in range(0, self.c + 1):
                    self.lines[self.r][c] = " "
        elif final == "X":
            k = int(params or "1")
            for c in range(self.c, min(self.cols, self.c + k)):
                self.lines[self.r][c] = " "
        elif final == "A":
            self.r = max(0, self.r - int(params or "1"))
        elif final == "B":
            self.r = min(self.rows - 1, self.r + int(params or "1"))
        elif final == "C":
            self.c = min(self.cols - 1, self.c + int(params or "1"))
        elif final == "D":
            self.c = max(0, self.c - int(params or "1"))
        elif final in ("h", "l"):
            pass
        # m (SGR), r (scroll region), and the rest: ignored

    def text(self):
        return "\n".join("".join(l).rstrip() for l in self.lines)

if __name__ == "__main__":
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    cols = int(sys.argv[2]) if len(sys.argv) > 2 else 80
    sc = Screen(rows, cols)
    sc.feed(sys.stdin.buffer.read())
    print(sc.text())
