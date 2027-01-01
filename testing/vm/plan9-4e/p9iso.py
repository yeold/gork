#!/usr/bin/env python3
"""p9iso.py ISO OUTDIR: extract a Plan 9 mk9660 ISO with its real names.

The 9p.io Plan 9 Fourth Edition CD was written by Plan 9's mk9660, which
records the real (lower-case, long, UTF-8) name, owner and mode in a Plan 9
extension in the ISO's System Use Area instead of Rock Ridge.  7z and other
ISO tools mis-read it (they drop or mangle names such as 386/bin/aux,
rc/bin/a: and sys/doc/8½), and the installer's own 9660srv in the boot
kernel fails on the stock image with "bad character in file name".

This reads the primary volume descriptor, walks the directories, and takes
each entry's name and mode from the Plan 9 SUA (name, uid, gid, mode), or
from the lower-cased ISO name when the SUA has no name.  The result can be
repacked as a Rock Ridge ISO (genisoimage -R), which the installer's 9660srv
does read.
"""
import os
import struct
import sys

SECTOR = 2048


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def parse_sua(su):
    """Return (name or None, mode or None) from a Plan 9 SUA."""
    if not su:
        return None, None
    nl = su[0]
    name = su[1:1 + nl] if nl else None
    p = 1 + nl
    if p >= len(su):
        return name, None
    p += 1 + su[p]          # uid
    if p >= len(su):
        return name, None
    p += 1 + su[p]          # gid
    if p & 1:               # pad to even
        p += 1
    if p + 4 > len(su):
        return name, None
    return name, u32(su, p)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    iso, out = sys.argv[1], sys.argv[2]
    data = open(iso, "rb").read()
    pvd = data[16 * SECTOR:17 * SECTOR]
    if pvd[1:6] != b"CD001":
        sys.exit("%s: no ISO9660 primary volume descriptor" % iso)
    root_lba = u32(pvd, 158)
    root_size = u32(pvd, 166)

    def entries(lba, size):
        buf = data[lba * SECTOR:lba * SECTOR + size]
        i = 0
        while i < len(buf):
            rl = buf[i]
            if rl == 0:
                ns = ((i // SECTOR) + 1) * SECTOR
                if ns >= len(buf):
                    break
                i = ns
                continue
            rec = buf[i:i + rl]
            i += rl
            if len(rec) < 34:
                continue
            nl = rec[32]
            isoname = rec[33:33 + nl]
            if isoname in (b"\x00", b"\x01"):
                continue
            pad = 1 if nl % 2 == 0 else 0
            p9name, mode = parse_sua(rec[33 + nl + pad:])
            if p9name:
                name = p9name.decode("utf-8", "surrogateescape")
            else:
                name = isoname.decode("latin1").lower()
            isdir = bool(rec[25] & 0x02)
            if mode is not None:
                if mode & 0x80000000:
                    isdir = True
                perm = mode & 0o777
            else:
                perm = 0o555 if isdir else 0o444
            yield name, isdir, u32(rec, 2), u32(rec, 10), perm, rec[25]

    def walk(lba, size, path):
        seen = set()
        for name, isdir, elba, esize, perm, flags in entries(lba, size):
            if name in seen:
                continue
            seen.add(name)
            if "/" in name or name in (".", "..") or \
                    not name or name.startswith("/"):
                continue
            p = os.path.join(path, name)
            if isdir:
                os.makedirs(p, mode=0o755, exist_ok=True)
                walk(elba, esize, p)
                os.chmod(p, 0o755)
            else:
                with open(p, "wb") as f:
                    f.write(data[elba * SECTOR:elba * SECTOR + esize])
                os.chmod(p, perm or 0o644)

    os.makedirs(out, exist_ok=True)
    walk(root_lba, root_size, out)
    print("p9iso: extracted %s to %s" % (iso, out))


if __name__ == "__main__":
    main()
