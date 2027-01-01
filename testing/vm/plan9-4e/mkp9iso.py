#!/usr/bin/env python3
"""mkp9iso.py INDIR ISO: build a Plan 9 mk9660-style ISO from a directory.

The Plan 9 Fourth Edition installer's 9660srv reads Plan 9's own extension
(the ISO's volume system id starts "PLAN 9"): each directory record carries
name, uid, gid and a both-endian mode in its System Use Area, and the ISO
identifier is just a throwaway alias.  It does not reliably read the stock
CD (or a Rock Ridge rebuild thereof) in this VM, so we write the same format
ourselves from the extracted tree (p9iso.py): names up to 27 bytes, mode
bits, and the directory layout below.

Layout: PVD at sector 16 (copied from a template so only the fields we need
change), terminator at 17, directories and then file data, each starting on
a sector.  Records never cross a sector boundary.
"""
import os
import struct
import sys

SECTOR = 2048
DMDIR = 0x80000000


def both16(v):
    return struct.pack("<H", v) + struct.pack(">H", v)


def both32(v):
    return struct.pack("<I", v) + struct.pack(">I", v)


def p9sua(path_name, mode):
    """Plan 9 SUA: name, uid, gid, pad to even record offset, mode x2."""
    out = bytearray()
    n = path_name.encode("utf-8")
    out.append(len(n))
    out += n
    for who in (b"sys", b"sys"):
        out.append(len(who))
        out += who
    return out, mode


class Node:
    def __init__(self, name, path, isdir):
        self.name = name
        self.path = path
        self.isdir = isdir
        self.children = []
        self.size = 0
        self.lba = 0
        self.drec_size = 0
        self.perm = 0o755 if isdir else 0o644
        self.dirsectors = 0


def record_len(namelen, sualen):
    # 33 bytes fixed + name + pad (if name length even) + SUA
    pad = 1 if namelen % 2 == 0 else 0
    return 33 + namelen + pad + sualen


def sua_len(p9name):
    n = len(p9name.encode("utf-8")) if p9name else 0
    # name + uid + gid + optional pad + 8-byte mode
    l = 1 + n + 1 + 3 + 1 + 3
    off = 33 + 1  # placeholder; alignment computed per record
    return l


def build_sua(p9name, mode, sua_offset):
    n = p9name.encode("utf-8") if p9name else b""
    out = bytearray()
    out.append(len(n))
    out += n
    for who in (b"sys", b"sys"):
        out.append(len(who))
        out += who
    # 9660srv skips one byte when the pointer after gid is odd; its pointer
    # parity matches the record-relative offset (buffers are even-aligned).
    if (sua_offset + len(out)) & 1:
        out.append(0)
    out += both32(mode)
    return bytes(out)


def make_record(iso_name, p9name, lba, size, isdir, mode):
    ison = iso_name.encode("latin1")
    flags = 2 if isdir else 0
    date = bytes([120, 1, 1, 0, 0, 0, 0])
    head = bytearray()
    head.append(0)  # reclen, filled later
    head.append(0)  # attrlen
    head += both32(lba)
    head += both32(size)
    head += date
    head.append(flags)
    head.append(0)  # unitsize
    head.append(0)  # gapsize
    head += both16(1)  # volume sequence number
    head.append(len(ison))
    head += ison
    if len(ison) % 2 == 0:
        head.append(0)
    sua = build_sua(p9name, mode | (DMDIR if isdir else 0), len(head))
    rec = head + sua
    if len(rec) & 1:
        rec.append(0)
    rec[0] = len(rec)
    return bytes(rec)


def collect(root):
    allnodes = []
    files = []

    def rec(dirpath, name):
        node = Node(name, dirpath, True)
        allnodes.append(node)
        entries = sorted(os.listdir(dirpath))
        for e in entries:
            p = os.path.join(dirpath, e)
            if os.path.isdir(p) and not os.path.islink(p):
                node.children.append(rec(p, e))
            else:
                st = os.lstat(p)
                f = Node(e, p, False)
                f.size = st.st_size
                f.perm = st.st_mode & 0o777
                node.children.append(f)
                files.append(f)
        return node

    top = rec(root, "")
    return top, allnodes, files


def dir_records(dnode, parent_lba):
    """Build (records-without-lba-fix, size) for a directory node.

    Two passes are needed because '.'/'..' and each entry carry LBAs; sizes
    are the same in both, so we size the directory first with dummy LBAs.
    """
    def build(self_lba, par_lba):
        recs = []
        # ".", ".." use ISO names \x00 and \x01 with Plan 9 SUA name empty
        recs.append(make_record("\x00", "", self_lba, 0, True, 0o775))
        recs.append(make_record("\x01", "", par_lba, 0, True, 0o775))
        n = 0
        for c in dnode.children:
            iso = ("F%06d.;1" % n) if not c.isdir else ("D%06d" % n)
            n += 1
            recs.append(make_record(iso, c.name, c.lba,
                                    c.drec_size if c.isdir else c.size,
                                    c.isdir, c.perm))
        return recs

    dummy = build(0, 0)
    sectors = 0
    pos = 0
    for r in dummy:
        if pos + len(r) > SECTOR:
            sectors += 1
            pos = 0
        pos += len(r)
    if pos:
        sectors += 1
    return sectors * SECTOR


def pack(recs):
    out = bytearray()
    for r in recs:
        rem = SECTOR - (len(out) % SECTOR)
        if len(r) > rem:
            out += b"\x00" * rem
        out += r
    if len(out) % SECTOR:
        out += b"\x00" * (SECTOR - len(out) % SECTOR)
    return bytes(out)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    root, iso = sys.argv[1], sys.argv[2]
    top, dirs, files = collect(root)

    # Directory sizes, children before parents (a parent's records carry
    # each subdirectory's size)
    for d in reversed(dirs):
        d.drec_size = dir_records(d, 0)

    # Assign LBAs: sector 16 = PVD, 17 = terminator, then dirs, then files
    lba = 18
    for d in dirs:
        d.lba = lba
        lba += d.drec_size // SECTOR
    for f in files:
        f.lba = lba if f.size else 0
        if f.size:
            lba += (f.size + SECTOR - 1) // SECTOR
    total_sectors = lba

    with open(iso, "wb") as out:
        out.truncate(16 * SECTOR)
        # PVD template: reuse the fields of a standard one
        pvd = bytearray(SECTOR)
        pvd[0] = 1
        pvd[1:6] = b"CD001"
        pvd[6] = 1
        pvd[8:40] = b"PLAN 9 BOOT ISO9660".ljust(32)
        pvd[40:72] = b"PLAN 9 4E".ljust(32)
        pvd[80:88] = both32(total_sectors)
        pvd[120:124] = both16(1)
        pvd[124:128] = both16(1)
        pvd[128:132] = both16(SECTOR)
        # path table sizes can be zero: 9660srv does not use them
        pvd[132:136] = both32(0)
        pvd[140:144] = struct.pack("<I", 0)
        pvd[881] = 1
        # The PVD's root directory record is a fixed 34 bytes with no SUA
        rootrec = bytearray(34)
        rootrec[0] = 34
        rootrec[2:10] = both32(top.lba)
        rootrec[10:18] = both32(top.drec_size)
        rootrec[18:25] = bytes([120, 1, 1, 0, 0, 0, 0])
        rootrec[25] = 2
        rootrec[28:32] = both16(1)
        rootrec[32] = 1
        rootrec[33:34] = b"\x00"
        pvd[156:190] = rootrec
        out.seek(16 * SECTOR)
        out.write(pvd)
        term = bytearray(SECTOR)
        term[0] = 255
        term[1:6] = b"CD001"
        term[6] = 1
        out.write(term)

        # Directory contents
        stack = [(top, top)]
        while stack:
            d, parent = stack.pop()
            out.seek(d.lba * SECTOR)
            recs = []
            recs.append(make_record("\x00", "", d.lba, d.drec_size,
                                    True, 0o775))
            recs.append(make_record("\x01", "", parent.lba, parent.drec_size,
                                    True, 0o775))
            n = 0
            for c in d.children:
                iso_name = ("F%06d.;1" % n) if not c.isdir else ("D%06d" % n)
                n += 1
                recs.append(make_record(iso_name, c.name, c.lba,
                                        c.drec_size if c.isdir else c.size,
                                        c.isdir, c.perm))
                if c.isdir:
                    stack.append((c, d))
            data = pack(recs)
            assert len(data) == d.drec_size, (d.name, len(data), d.drec_size)
            out.write(data)

        # File contents
        for f in files:
            if not f.size:
                continue
            out.seek(f.lba * SECTOR)
            with open(f.path, "rb") as src:
                left = f.size
                while left > 0:
                    b = src.read(min(left, 1 << 20))
                    if not b:
                        break
                    out.write(b)
                    left -= len(b)
        out.truncate(total_sectors * SECTOR)
    print("mkp9iso: %s -> %s (%d sectors, %d files, %d dirs)"
          % (root, iso, total_sectors, len(files), len(dirs)))


if __name__ == "__main__":
    main()
