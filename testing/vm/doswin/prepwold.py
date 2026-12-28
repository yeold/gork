#!/usr/bin/env python3
"""prepwold.py NAME: images to install an old Windows (3.0, 2.x, 1.x) by
hand on MS-DOS 6.22, in /vm/wold/NAME.vm: boot.img (DOS 6.22 disk 1; sys
c:, then a prompt in C:\\WS) and c.img with every file of the Windows
floppies in /vm/wold/NAME merged into C:\\WS."""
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
shutil.copy(glob.glob("/vm/w31/d/*/Disk1.img")[0], "boot.img")
def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)
write("config.sys", "FILES=40\nBUFFERS=20\nSHELL=A:\\COMMAND.COM A:\\ /E:1024 /P\n")
write("autoexec.bat", "@echo off\nprompt $p$g\npath a:\;c:\\\nsys c:\ncopy a:\\command.com c:\\\nc:\ncd \\ws\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)
sectors, start = 64 * 2048, 2048
with open("c.img", "wb") as f:
    f.truncate(sectors * 512)
    f.seek(446)
    def chs(lba):
        c, r = divmod(lba, 16 * 63)
        return bytes([r // 63, r % 63 + 1 | (c >> 8) << 6, c & 255])
    f.write(struct.pack("<B3sB3sII", 0x80, chs(start), 6, chs(sectors - 1), start, sectors - start))
    f.write(bytes(48) + b"\x55\xaa")
part = "c.img@@%d" % (start * 512)
sh("mformat", "-i", part, "-T", str(sectors - start), "-h", "16", "-s", "63", "-H", str(start), "::")
sh("mcopy", "-s", "-i", part, "ws", "::WS")
print(len(imgs), "disks,", len(os.listdir("ws")), "files in WS")
