#!/usr/bin/env python3
"""Windows 95 (OSR2) images in /vm/95: boot.img (the Windows 98 startup
floppy from /vm/ebd and /vm/cd, with our startup files), an empty c.img
and d.img with the WIN95 directory, MSBATCH.INF and SYS.COM."""
import glob, os, shutil, struct, subprocess, sys
KEY = sys.argv[1]
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)
os.chdir("/vm/95")
if not os.path.isdir("cd"):
    sh("7z", "x", "-y", "-ocd", "w95.iso", "WIN95", stdout=subprocess.DEVNULL)
shutil.copy(glob.glob("/vm/cd/[[]BOOT[]]/*")[0], "boot.img")
sh("mdel", "-i", "boot.img", "::JO.SYS")
def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)
write("config.sys", "DEVICE=HIMEM.SYS /TESTMEM:OFF\nFILES=60\nBUFFERS=30\nLASTDRIVE=Z\n")
write("autoexec.bat", "@echo off\npath a:\;d:\\\nfdisk /mbr\n"
      "d:\\win95\\smartdrv.exe 16384\nd:\ncd \\win95\n"
      "setup.exe /is /iq /im /id d:\\msbatch.inf\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)
write("msbatch.inf", f"""[Setup]
Express=1
InstallDir="C:\\WINDOWS"
InstallType=1
EBD=0
ProductID={KEY}
ChangeDir=0
OptionalComponents=1
Network=1
System=0
CCP=0
CleanBoot=0
Display=0
PenWinWarning=0
DevicePath=0
NoDirWarn=1
TimeZone="GMT"
Uninstall=0
VRC=0
NoPrompt2Boot=1

[NameAndOrg]
Name="gork"
Org="gork"
Display=0

[Network]
ComputerName="GORK95"
Workgroup="WORKGROUP"
Description="gork test"
Display=0
Clients=VREDIR
Protocols=MSTCP
DefaultProtocol=MSTCP
Security=SHARE

[MSTCP]
DHCP=1
DNS=0
WINS=D

[Printers]
""")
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
shutil.copytree("cd/WIN95", "d/WIN95")
shutil.copy("msbatch.inf", "d/MSBATCH.INF")
shutil.copy([p for p in glob.glob("/vm/ebd/*") if p.lower().endswith("sys.com")][0], "d/SYS.COM")
sh("du", "-sm", "d")
fat_disk("c.img", 1016, None, 0x80)
fat_disk("d.img", 1016, "d", 0)
print("images built")
