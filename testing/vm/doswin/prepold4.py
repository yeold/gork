#!/usr/bin/env python3
"""prepold4.py NAME: as prepwold.py, but on MS-DOS 4.01: boot.img is its
"Setup" disk with our startup files (a prompt in C:\\WS), and c.img a
32 MB disk laid out the way MS-DOS 4.01 reads (see dostest.py)."""
import glob, os, shutil, struct, subprocess, sys
name = sys.argv[1]
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)
vm = "/vm/wold/%s.vm" % name
os.makedirs(vm, exist_ok=True)
imgs = sorted(p for p in glob.glob("/vm/wold/%s/*/*" % name) if p.lower().endswith(".img"))
os.chdir(vm)
shutil.rmtree("ws", ignore_errors=True); os.makedirs("ws")
for i in imgs:
    subprocess.run(["mcopy", "-n", "-s", "-i", i, "::*", "ws/"], stderr=subprocess.DEVNULL)
shutil.copy("/vm/wold/dos401-boot.img", "boot.img")
def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)
write("config.sys", "FILES=40\nBUFFERS=20\nSHELL=A:\\COMMAND.COM A:\\ /E:1024 /P\n")
write("autoexec.bat", "@echo off\nprompt $p$g\npath a:\;c:\\\nc:\ncd \\ws\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)
sectors, start = 65 * 1008, 63
with open("c.img", "wb") as f:
    f.truncate(sectors * 512)
    f.seek(446)
    def chs(lba):
        c, r = divmod(lba, 16 * 63)
        return bytes([r // 63, r % 63 + 1 | (c >> 8) << 6, c & 255])
    f.write(struct.pack("<B3sB3sII", 0x80, chs(start), 4, chs(sectors - 1), start, sectors - start))
    f.write(bytes(48) + b"\x55\xaa")
part = "c.img@@%d" % (start * 512)
sh("mformat", "-i", part, "-T", str(sectors - start), "-h", "16", "-s", "63", "-H", str(start), "-c", "4", "::")
with open("c.img", "r+b") as f:
    f.seek(start * 512 + 3); f.write(b"MSDOS4.0")
sh("mcopy", "-s", "-i", part, "ws", "::WS")
print(len(imgs), "disks,", len(os.listdir("ws")), "files in WS")
