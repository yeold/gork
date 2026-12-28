#!/usr/bin/env python3
"""Windows NT 4.0 Workstation images in /vm/nt4: boot.img (the Windows 98
startup floppy, with our startup files: it runs WINNT.EXE from DOS), an
empty c.img and d.img with the I386 directory and UNATTEND.TXT."""
import glob, os, shutil, struct, subprocess, sys
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)
os.chdir("/vm/nt4")
KEY = open("key.txt").read().strip()
if not os.path.isdir("cd"):
    sh("7z", "x", "-y", "-ocd", "nt4.iso", "I386", stdout=subprocess.DEVNULL)
shutil.copy(glob.glob("/vm/cd/[[]BOOT[]]/*")[0], "boot.img")
sh("mdel", "-i", "boot.img", "::JO.SYS")
def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)
write("config.sys", "DEVICE=HIMEM.SYS /TESTMEM:OFF\nFILES=60\nBUFFERS=30\nLASTDRIVE=Z\n")
# lock: DOS 7 refuses the direct disk writes WINNT.EXE makes for the boot
# sector.  /b: no setup floppies.
write("autoexec.bat", "@echo off\npath a:\;d:\\\nfdisk /mbr\nd:\\smartdrv.exe 16384\n"
      "echo y| lock c:\nd:\ncd \\i386\n"
      "winnt.exe /b /s:d:\\i386 /u:d:\\unattend.txt\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)
write("unattend.txt", f"""[Unattended]
OemPreinstall = no
NoWaitAfterTextMode = 1
NoWaitAfterGUIMode = 1
FileSystem = LeaveAlone
ExtendOEMPartition = 0
ConfirmHardware = no
NtUpgrade = no
Win31Upgrade = no
TargetPath = WINNT
OverwriteOemFilesOnUpgrade = no

[UserData]
FullName = "gork"
OrgName = "gork"
ComputerName = GORKNT4
ProductId = "{KEY}"

[GuiUnattended]
OemSkipWelcome = 1
OEMBlankAdminPassword = 1
TimeZone = "(GMT) Greenwich Mean Time; Dublin, Edinburgh, London"

[Display]
ConfigureAtLogon = 0
BitsPerPel = 8
XResolution = 640
YResolution = 480
VRefresh = 60
AutoConfirm = 1

[Network]
DetectAdapters = DetectParams
InstallProtocols = ProtocolsSection
JoinWorkgroup = WORKGROUP

[DetectParams]
DetectCount = 1

[ProtocolsSection]
TC = TCParams

[TCParams]
DHCP = yes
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
shutil.copytree("cd/I386", "d/I386")
shutil.copy("unattend.txt", "d/UNATTEND.TXT")
shutil.copy([p for p in glob.glob("/vm/cd/*/*") if p.lower().endswith("smartdrv.exe")][0], "d/SMARTDRV.EXE")
sh("du", "-sm", "d")
fat_disk("c.img", 1016, None, 0x80)
fat_disk("d.img", 1016, "d", 0)
print("images built")
