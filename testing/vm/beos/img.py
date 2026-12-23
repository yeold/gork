#!/usr/bin/env python3
"""img.py: derive the bootable media from the BeOS 5 PE Max Edition CD.

  dl/max.img    BeOS5PEMaxEditionV21.img from the CD (BFS volume, 620 MB)
  dl/floppyP4.img   the Max boot ISO from the CD
  dl/maxfix.img the live image with two fixes: UserBootscript starts a
                Terminal, and the zz serial driver's ELF magic is broken
                (zz probes the ISA config manager and crashes input_server
                on QEMU)
  dl/boot.img   the 1.44 MB boot floppy at offset 51200 of floppyP4.img
"""
import os, sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")),
    "beos", "dl")

MAX = os.path.join(D, "max.img")
FIX = os.path.join(D, "maxfix.img")
FLP = os.path.join(D, "floppyP4.img")
BOOT = os.path.join(D, "boot.img")

if not os.path.exists(FIX):
    a = bytearray(open(MAX, "rb").read())
    if len(a) != 650117120:
        sys.exit("img.py: unexpected max.img size %d" % len(a))
    # UserBootscript: 175-byte fixed slot, currently the Max startup list
    off = 28772352
    if bytes(a[off:off + 17]) != b"ls /dev/misc > /de":
        sys.exit("img.py: unexpected UserBootscript at %d" % off)
    new = b"/boot/beos/apps/Terminal &\n".ljust(175, b"\n")
    a[off:off + 175] = new
    # zz serial driver ELF magic (one byte) -> not an ELF, driver skipped
    if a[618924035:618924036] != b"F":
        sys.exit("img.py: unexpected byte at 618924035")
    a[618924035:618924036] = b"X"
    open(FIX, "wb").write(a)
    print("img.py: wrote", FIX)

if not os.path.exists(BOOT):
    f = open(FLP, "rb").read()
    b = f[51200:51200 + 1474560]
    open(BOOT, "wb").write(b)
    print("img.py: wrote", BOOT)
