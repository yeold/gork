#!/usr/bin/env python3
"""vga.py WORKDIR: print the guest's 80x25 VGA text screen.

Thin command-line wrapper around vmcon.Console.screen(), for shell
scripts: the screen is read through the QEMU monitor from VGA text
memory at 0xB8000, starting at the CRTC start address (Minix scrolls
by moving the start address, not by copying the buffer).  WORKDIR
holds mon.sock.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vmcon import Console

if len(sys.argv) != 2:
    sys.exit(__doc__)
print(Console(sys.argv[1]).screen())
