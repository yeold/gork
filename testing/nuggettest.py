#!/usr/bin/env python3
"""Check gork-<version>-nugget.zip (or a bare flat binary) for Nugget Linux 68K.

Usage:  python3 testing/nuggettest.py out/gork-<version>-nugget.zip

The binary is a bFLT (flat) file for a 68000 with no MMU:
  - it must be big-endian bFLT rev 4 with the PIC GOT flag, and carry its
    relocation table (gcc -msep-data puts data/strings through a5, and
    without the relocs the kernel cannot patch the GOT);
  - data, bss and the stack share one contiguous power-of-two block on a
    4 MB machine: bss_end - data_start + stack_size must be <= 31744 bytes
    so that a 32 KB block starts gork even when memory is fragmented.

This checks the flat file's shape on the host.  The live run is in MAME's
macplus (or Snow) against testing/fakeapi.c: it needs an Apple Mac Plus
ROM, which is not in this tree; see docs/build/nugget.md for the commands.
"""
import os, struct, sys, zipfile

BLOCK_MAX = 31744          # 31 KiB: under 32 KiB needs only a 32 KiB block
FLAG_RAM, FLAG_GOT, FLAG_ZFLAT = 1, 2, 4


def check_flat(name, data):
    if len(data) < 64 or data[:4] != b"bFLT":
        raise AssertionError("%s: not a bFLT flat binary" % name)
    (magic, rev, entry, dstart, dend, bend, stack, rstart, rcount,
     flags) = struct.unpack(">10I", data[:40])
    print("ok: %s: bFLT rev %d, text %d, data %d, bss %d, stack %d, relocs %d"
          % (name, rev, dstart, dend - dstart, bend - dend, stack, rcount))
    assert rev == 4, rev
    assert flags & FLAG_GOT, "compiled without -msep-data (no PIC GOT)"
    assert not (flags & FLAG_ZFLAT), "compressed bFLT is not expected"
    assert len(data) >= 64
    assert dstart >= 64 and dstart < dend <= bend, (dstart, dend, bend)
    assert entry < dstart, (entry, dstart)
    assert 0x1000 <= stack <= 0x4000, stack
    assert rcount > 0, "no relocation table"
    assert rstart >= dend, (rstart, dend)
    assert rstart + rcount * 4 <= len(data), (rstart, rcount, len(data))
    for i in range(rcount):
        off = struct.unpack(">I", data[rstart + 4 * i:rstart + 4 * i + 4])[0]
        assert off < bend, "relocation %d at 0x%x is past bss 0x%x" % (i, off, bend)
    block = bend - dstart + stack
    assert block <= BLOCK_MAX, ("data+bss+stack = %d > %d: needs a 64 KB "
                                "block" % (block, BLOCK_MAX))
    print("ok: %s: data+bss+stack = %d bytes (fits a 32 KB flat block)"
          % (name, block))


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "out/gork-nugget.zip"
    if os.path.isdir(arg):
        cands = sorted(f for f in os.listdir(arg)
                       if f.startswith("gork-") and f.endswith("-nugget.zip"))
        if not cands:
            raise SystemExit("no gork-*-nugget.zip in %s" % arg)
        arg = os.path.join(arg, cands[-1])
    if not os.path.isfile(arg):
        raise SystemExit("no such file: %s" % arg)
    if zipfile.is_zipfile(arg):
        with zipfile.ZipFile(arg) as z:
            names = set(z.namelist())
            for need in ("gork", "gork.conf", "README.md", "LICENSE", "BUILD.md"):
                assert need in names, "%s: missing %s" % (arg, need)
            data = z.read("gork")
        check_flat(os.path.basename(arg) + ":gork", data)
    else:
        with open(arg, "rb") as f:
            data = f.read()
        check_flat(os.path.basename(arg), data)
    print("all Nugget flat-binary checks passed")


if __name__ == "__main__":
    main()
