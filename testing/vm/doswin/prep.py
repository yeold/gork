#!/usr/bin/env python3
"""Build the images for an unattended Windows 98 SE install in QEMU:
boot.img (the CD's startup floppy with our startup files), c.img (empty,
bootable FAT16) and d.img (the WIN98 directory, MSBATCH.INF, SYS.COM)."""
import glob, os, shutil, struct, subprocess, sys

VM = "/vm"
KEY = sys.argv[1]
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)

os.chdir(VM)
if not os.path.isdir("cd"):
    sh("7z", "x", "-y", "-ocd", "w98.iso", stdout=subprocess.DEVNULL)
boot_src = glob.glob("cd/[[]BOOT[]]/*")[0]
shutil.copy(boot_src, "boot.img")
sh("mcopy", "-n", "-i", "boot.img", "::EBD.CAB", "ebd.cab")
sh("cabextract", "-q", "-d", "ebd", "ebd.cab")

def write(path, body):
    with open(path, "w", newline="\r\n") as f: f.write(body)

write("config.sys", "DEVICE=HIMEM.SYS /TESTMEM:OFF\nFILES=60\nBUFFERS=30\nLASTDRIVE=Z\n")
write("autoexec.bat", "@echo off\npath a:\;d:\\\nd:\\sys.com c:\nfdisk /mbr\n"
      "d:\\win98\\smartdrv.exe 16384\nd:\ncd \\win98\n"
      "setup.exe /is /iq /im /ie d:\\msbatch.inf\n")
for n in ("config.sys", "autoexec.bat"):
    sh("mcopy", "-o", "-i", "boot.img", n, "::" + n)

write("msbatch.inf", f"""[BatchSetup]
Version=3.0 (32-bit)
SaveDate=10/12/26

[Version]
Signature = "$CHICAGO$"

[Setup]
Express=1
InstallDir="C:\\WINDOWS"
InstallType=1
ProductKey="{KEY}"
EBD=0
ShowEula=0
ChangeDir=0
OptionalComponents=1
Network=1
System=0
CCP=0
CleanBoot=0
Display=0
DevicePath=0
NoDirWarn=1
TimeZone="GMT"
Uninstall=0
NoPrompt2Boot=1

[NameAndOrg]
Name="gork"
Org="gork"
Display=0

[Network]
ComputerName="GORK98"
Workgroup="WORKGROUP"
Description="gork test"
Display=0
PrimaryLogon=Windows Logon
Clients=VREDIR
Protocols=MSTCP
Security=SHARE

[MSTCP]
DHCP=1
DNS=0
WINS=D

[OptionalComponents]
"Accessibility Options"=0
"Desktop Wallpaper"=0
"Screen Savers"=0
"Online Services"=0
"Outlook Express"=0
"Web TV for Windows"=0

[Printers]
""")

def fat_disk(name, mb, tree, active):
    # Whole cylinders, so that mformat keeps the 16 x 63 geometry in the
    # boot sector; Windows 98 Setup refuses the drive (SU0013) otherwise.
    sectors, start = mb * 1008, 1008
    with open(name, "wb") as f:
        f.truncate(sectors * 512)
        f.seek(446)
        def chs(lba):
            c, r = divmod(lba, 16 * 63)
            return bytes([r // 63, r % 63 + 1 | (c >> 8) << 6, c & 255])
        f.write(struct.pack("<B3sB3sII", active, chs(start), 6,
                            chs(sectors - 1), start, sectors - start))
        f.write(bytes(48) + b"\x55\xaa")
    part = "%s@@%d" % (name, start * 512)
    sh("mformat", "-i", part, "-T", str(sectors - start), "-h", "16",
       "-s", "63", "-H", str(start), "::")
    if tree:
        sh("mcopy", "-s", "-i", part, *glob.glob(os.path.join(tree, "*")), "::")

# 16 heads x 63 sectors x 1023 cylinders: under the 504 MB where the BIOS
# starts translating the geometry.
MB = 1016      # cylinders
shutil.rmtree("d", ignore_errors=True)
os.makedirs("d")
win = [p for p in glob.glob("cd/*") if os.path.basename(p).lower() == "win98"][0]
shutil.copytree(win, "d/WIN98")
shutil.copy("msbatch.inf", "d/MSBATCH.INF")
shutil.copy([p for p in glob.glob("ebd/*") if p.lower().endswith("sys.com")][0], "d/SYS.COM")
sh("du", "-sm", "d")
fat_disk("c.img", MB, None, 0x80)
fat_disk("d.img", MB, "d", 0)
print("images built")
