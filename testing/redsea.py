#!/usr/bin/env python3
"""redsea.py - read and write ZealOS/TempleOS RedSea file system images.

RedSea (src/Kernel/BlkDev/FileSysRedSea.ZC):
  64-byte directory entries: u16 attr, char name[38], u64 clus, u64 size,
  u32 time, i32 date.  Blocks are absolute 512-byte sectors; files are
  contiguous; the allocation bitmap is 1 bit per block for blocks starting
  at data_area = drv_offset + bitmap_sects, stored at drv_offset+1.
  CRedSeaBoot (512 bytes) at drv_offset: 3 jump bytes, u8 signature 0x88,
  u8 reserved[4], u64 drv_offset, sects, root_clus, bitmap_sects, unique_id,
  u8 code[462], u16 0xAA55.

Used by testing/zealostest.py to put the HolyC client into the live CD
and to build a data disk.
"""
import struct

RS_ATTR_DIR = 0x10
RS_ATTR_ARCHIVE = 0x20
RS_ATTR_CONTIGUOUS = 0x400
SECTOR = 512

class RedSea:
    def __init__(self, data, drv_offset):
        self.data = data
        self.drv = drv_offset
        self.sects = struct.unpack_from('<Q', data, drv_offset * SECTOR + 16)[0]
        self.root = struct.unpack_from('<Q', data, drv_offset * SECTOR + 24)[0]
        self.bm = struct.unpack_from('<Q', data, drv_offset * SECTOR + 32)[0]
        self.data_area = drv_offset + self.bm
        self.max_blk = drv_offset + self.sects

    @classmethod
    def from_image(cls, data):
        for off in range(0, len(data) - SECTOR, SECTOR):
            if data[off + 3] == 0x88 and struct.unpack_from('<H', data, off + 510)[0] == 0xAA55:
                return cls(bytearray(data), off // SECTOR)
        raise ValueError('no RedSea boot block')

    def blocks(self, clus, n):
        return self.data[clus * SECTOR:(clus + n) * SECTOR]

    def bitmap_bit(self, blk):
        i = blk - self.data_area
        b = self.data[(self.drv + 1) * SECTOR + (i >> 3)]
        return (b >> (i & 7)) & 1

    def set_bitmap_bit(self, blk, val=1):
        i = blk - self.data_area
        o = (self.drv + 1) * SECTOR + (i >> 3)
        if val:
            self.data[o] |= 1 << (i & 7)
        else:
            self.data[o] &= ~(1 << (i & 7)) & 0xff

    def entries(self, clus, size):
        d = self.blocks(clus, (size + SECTOR - 1) // SECTOR)
        out = []
        for o in range(0, len(d) - 63, 64):
            attr, name, cl, sz, tm, dt = struct.unpack_from('<H38sQQIi', d, o)
            nm = name.split(b'\0')[0].decode('latin1')
            if not nm:
                break
            out.append((nm, attr, cl, sz, tm, dt))
        return out

    def root_size(self):
        return struct.unpack_from('<Q', self.blocks(self.root, 1), 48)[0]

    def read_file(self, clus, size):
        return self.blocks(clus, (size + SECTOR - 1) // SECTOR)[:size]

    def find(self, path):
        """Return (attr, clus, size) for an absolute path like '/Home/X'."""
        parts = [p for p in path.split('/') if p]
        # root entries: first entry's clus is root
        clus = self.root
        size = self.root_size()
        attr = RS_ATTR_DIR
        for i, name in enumerate(parts):
            found = None
            for nm, a, c, s, tm, dt in self.entries(clus, size):
                if nm.lower() == name.lower():
                    found = (a, c, s)
                    break
            if found is None:
                raise KeyError(path)
            attr, clus, size = found
        return attr, clus, size

    def slot_offset(self, dir_path, name):
        """Offset in self.data of the dir entry named name (or a free slot)."""
        attr, clus, size = self.find(dir_path) if dir_path != '/' else (RS_ATTR_DIR, self.root, self.root_size())
        nblk = (size + SECTOR - 1) // SECTOR
        base = clus * SECTOR
        free_off = None
        for o in range(0, nblk * SECTOR, 64):
            a, nm, cl, sz, tm, dt = struct.unpack_from('<H38sQQIi', self.data, base + o)
            ename = nm.split(b'\0')[0].decode('latin1')
            if not ename or (a & 0x100):
                if free_off is None:
                    free_off = base + o
                continue
            if ename.lower() == name.lower():
                return base + o, False
        if free_off is None:
            raise ValueError('directory full: %s' % dir_path)
        return free_off, True

    def alloc(self, n, first_free=None):
        """Find n contiguous free blocks after the last used one."""
        last = 0
        for blk in range(self.data_area, self.max_blk):
            if self.bitmap_bit(blk):
                last = blk
        start = (last + 1) if last else self.data_area
        if first_free is not None:
            start = max(start, first_free)
        for blk in range(start, start + n):
            if blk < self.data_area:
                continue
            if self.bitmap_bit(blk) and blk < self.max_blk:
                raise ValueError('no free run')
        return start

    def add_file(self, dir_path, name, content, replace=True):
        if isinstance(content, str):
            content = content.encode('latin1')
        nblk = max(1, (len(content) + SECTOR - 1) // SECTOR)
        clus = self.alloc(nblk)
        self.ensure_capacity(clus + nblk)
        self.data[clus * SECTOR:clus * SECTOR + len(content)] = content
        for b in range(clus, clus + nblk):
            self.set_bitmap_bit(b, 1)
        off, isnew = self.slot_offset(dir_path, name)
        nm = name.encode('latin1')[:37] + b'\0'
        struct.pack_into('<H38sQQIi', self.data, off,
                         RS_ATTR_ARCHIVE | RS_ATTR_CONTIGUOUS, nm, clus,
                         len(content), 0, 0)
        return clus

    def ensure_capacity(self, need_blk):
        """Grow the volume (and the image) if need_blk is past the bitmap."""
        cover = self.data_area + self.bm * 4096
        if need_blk >= cover:
            extra_sects = (need_blk - cover) // 4096 + 1
            # move the bitmap? no: just increase bm? bitmap is fixed at drv+1.
            raise ValueError('volume bitmap full')
        if need_blk >= self.max_blk:
            self.sects = need_blk - self.drv + 1
            self.max_blk = need_blk + 1
            struct.pack_into('<Q', self.data, self.drv * SECTOR + 16, self.sects)
        if len(self.data) < (need_blk + 1) * SECTOR:
            self.data.extend(b'\0' * ((need_blk + 1) * SECTOR - len(self.data)))

def build_disk(total_sectors, files, root_blocks=8, start_sector=2048):
    """Build a whole-disk image with one RedSea partition of type 0x88."""
    img = bytearray(total_sectors * SECTOR)
    data = img
    data[510:512] = struct.pack('<H', 0xAA55)
    data[446 + 4] = 0x88
    struct.pack_into('<II', data, 446 + 8, start_sector, total_sectors - start_sector)
    # boot block
    o = start_sector * SECTOR
    data[o:o + 3] = b'\xeb\x3c\x90'
    data[o + 3] = 0x88
    part = total_sectors - start_sector
    bm = (part + 4095) // 4096
    data_area = start_sector + bm
    root = data_area + 1
    struct.pack_into('<QQQQQ', data, o + 8, start_sector, part, root, bm, 0x5a3453000001)
    data[o + 510:o + 512] = struct.pack('<H', 0xAA55)
    # build a RedSea object over it and allocate
    rs = RedSea(img, start_sector)
    # mark bitmap block (data_area) and root dir blocks used
    rs.set_bitmap_bit(data_area, 1)
    for b in range(root, root + root_blocks):
        rs.set_bitmap_bit(b, 1)
    # root dir entries
    ents = []
    def dirent(name, attr, clus, size):
        nm = name.encode('latin1')[:37] + b'\0'
        return struct.pack('<H38sQQIi', attr, nm, clus, size, 0, 0)
    ents.append(dirent('.', RS_ATTR_DIR | RS_ATTR_CONTIGUOUS, root, root_blocks * SECTOR))
    ents.append(dirent('..', RS_ATTR_DIR | RS_ATTR_CONTIGUOUS, root, 0))
    for name, content in files.items():
        if isinstance(content, str):
            content = content.encode('latin1')
        nblk = max(1, (len(content) + SECTOR - 1) // SECTOR)
        # first file goes right after the root dir
        clus = rs.alloc(nblk, root + root_blocks)
        for b in range(clus, clus + nblk):
            rs.set_bitmap_bit(b, 1)
        img[clus * SECTOR:clus * SECTOR + len(content)] = content
        ents.append(dirent(name, RS_ATTR_ARCHIVE | RS_ATTR_CONTIGUOUS, clus, len(content)))
    rootbytes = b''.join(ents)
    img[root * SECTOR:root * SECTOR + len(rootbytes)] = rootbytes
    return bytes(img)
