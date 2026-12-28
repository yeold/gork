#!/usr/bin/env python3
"""prepw31.py: images to install Windows 3.1 on MS-DOS 6.22 in /vm/w31,
unattended.  boot.img: DOS 6.22 disk 1 with our startup files (sys c:,
then Windows Setup with a settings file).  c.img: 64 MB FAT16 with the
six Windows disks merged in C:\\WS."""
import glob, os, shutil, struct, subprocess
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)
os.chdir("/vm/w31")
shutil.copy(glob.glob("d/*/Disk1.img")[0], "boot.img")
def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)
write("config.sys", "FILES=40\nBUFFERS=20\nSHELL=A:\\COMMAND.COM A:\\ /E:1024 /P\n")
write("autoexec.bat", "@echo off\nprompt $p$g\npath a:\;c:\\\nsys c:\n"
      "copy a:\\command.com c:\\\nc:\ncd \\ws\nsetup /h:c:\\ws\\auto.shh\necho SETUP-ENDED\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)
write("ws/AUTO.SHH", """[sysinfo]
showsysinfo=no

[configuration]
machine = ibm_compatible
display = vga
mouse = ps2mouse
network = nonet
keyboard = t4s0enha
language = enu
kblayout = nodll

[windir]
c:\\windows

[userinfo]
"gork"
"gork"

[dontinstall]
readmes
games
screensavers
bitmaps

[options]

[printers]

[endinstall]
configfiles = modify
endopt = exit
""")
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
sh("mmd", "-i", part, "::WS")
sh("mcopy", "-i", part, *glob.glob("ws/*"), "::WS")
print("images built")
