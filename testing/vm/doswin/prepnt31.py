#!/usr/bin/env python3
"""prepnt31.py: images to install Windows NT 3.1 in /vm/nt31 from DOS:
boot.img (MS-DOS 6.22 disk 1 with our startup files: fdisk /mbr, then
WINNT.EXE), blank.img (the floppy WINNT.EXE turns into its setup boot
disk), an empty c.img and d.img with the CD's I386 directory.  NT 3.1 has
neither an unattended nor a floppy-less install."""
import glob, os, shutil, struct, subprocess
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)
os.chdir("/vm/nt31")
if not os.path.isdir("cd"):
    sh("7z", "x", "-y", "-ocd", glob.glob("*/Disk01.iso")[0], stdout=subprocess.DEVNULL)
i386 = [p for p in glob.glob("cd/*") if os.path.basename(p).upper() == "I386"][0]
shutil.copy(glob.glob("/vm/w31/d/*/Disk1.img")[0], "boot.img")
def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)
write("config.sys", "DEVICE=D:\\HIMEM.SYS\nFILES=60\nBUFFERS=30\nLASTDRIVE=Z\n")
write("autoexec.bat", "@echo off\nprompt $p$g\npath a:\;d:\\\nfdisk /mbr\nd:\\smartdrv.exe 8192\nd:\ncd \\i386\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)
sh("mformat", "-C", "-f", "1440", "-i", "blank.img", "::")
def fat_disk(name, cyl, tree, active):
    sectors, start = cyl * 1008, 1008
    with open(name, "wb") as f:
        f.truncate(sectors * 512)
        f.seek(446)
        def chs(lba):
            c, r = divmod(lba, 16 * 63)
            return bytes([r // 63, r % 63 + 1 | (c >> 8) << 6, c & 255])
        f.write(struct.pack("<B3sB3sII", active, chs(start), 6, chs(sectors - 1), start, sectors - start))
        f.write(bytes(48) + b"\x55\xaa")
    part = "%s@@%d" % (name, start * 512)
    sh("mformat", "-i", part, "-T", str(sectors - start), "-h", "16", "-s", "63", "-H", str(start), "::")
    if tree:
        sh("mcopy", "-s", "-i", part, *glob.glob(os.path.join(tree, "*")), "::")
shutil.rmtree("d", ignore_errors=True)
os.makedirs("d")
shutil.copytree(i386, "d/I386")
for n in ("HIMEM.SYS", "SMARTDRV.EXE"):
    shutil.copy("/vm/w31/tree/WINDOWS/" + n, "d/" + n)
sh("du", "-sm", "d")
fat_disk("c.img", 600, None, 0x80)
fat_disk("d.img", 400, "d", 0)
print("images built")
