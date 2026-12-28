#!/usr/bin/env python3
"""prepnt5.py DIR NAME KEY: an unattended Windows 2000 or XP install in
/vm/DIR, from its own bootable CD (cd.iso there): sif.img, a floppy with
the answer file WINNT.SIF that Setup looks for, and an empty c.img."""
import os, subprocess, sys
d, name, key = sys.argv[1:4]
def sh(*cmd, **kw): subprocess.run(cmd, check=True, **kw)
os.chdir("/vm/" + d)
with open("winnt.sif", "w", newline="\r\n") as f:
    f.write(f"""[Data]
AutoPartition=1
MsDosInitiated="0"
UnattendedInstall="Yes"

[Unattended]
UnattendMode=FullUnattended
OemSkipEula=Yes
OemPreinstall=No
TargetPath=\\WINNT
Repartition=Yes
FileSystem=*
UnattendSwitch="yes"
WaitForReboot="No"

[GuiUnattended]
AdminPassword=*
EncryptedAdminPassword=NO
AutoLogon=Yes
AutoLogonCount=99
OEMSkipRegional=1
TimeZone=85
OemSkipWelcome=1

[UserData]
ProductID={key}
ProductKey={key}
FullName="gork"
OrgName="gork"
ComputerName={name}

[Display]
BitsPerPel=16
Xresolution=800
YResolution=600

[Identification]
JoinWorkgroup=WORKGROUP

[Networking]
InstallDefaultComponents=Yes
""")
sh("dd", "if=/dev/zero", "of=sif.img", "bs=1474560", "count=1", stderr=subprocess.DEVNULL)
sh("mformat", "-i", "sif.img", "-f", "1440", "::")
sh("mcopy", "-i", "sif.img", "winnt.sif", "::WINNT.SIF")
sh("qemu-img", "create", "-q", "-f", "qcow2", "c.img", "4G")
print("images built")
