#!/bin/sh
# Fetch the prebuilt Mac OS X 10.3 Panther (PowerPC) QEMU image:
# archive.org item 10-3-panther-desktop-2000x-1600, MacOSPanther.img (a
# 1.5 GB qcow2, 15 GB virtual).  It boots to the desktop on QEMU mac99
# with a sungem NIC (DHCP 10.0.2.15, host 10.0.2.2); user flappybob, no
# Developer Tools and no ssh by default (see README.md).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root panther)
D=$W/dl
mkdir -p "$D" "$W/shots" "$W/xfer"

vm_fetch "https://archive.org/download/10-3-panther-desktop-2000x-1600/MacOSPanther.img" \
    "$D/MacOSPanther.img" \
    854cb9ebda9a977a49dc0c6e0dc604e2436fbf949aeb5e7e2178e7e564972e47
# Xcode Tools 1.5 for 10.3 (the CD with gcc 3.3; installed in the guest as
# README.md says, after fetching it over HTTP)
vm_fetch "https://archive.org/download/691-5144-BMac_OS_X_Xcode_Tools._Install_Disc_v1.5_CD/691-5144-B%2CMac%20OS%20X%20Xcode%20Tools.%20Install%20Disc%20v1.5%20%28CD%29.iso" \
    "$D/xcode-1.5.iso" \
    dea6c977f1ebc36ff371aa518743fc6d71bbada74b5c958211b637c7f1cf7b55
echo "Mac OS X 10.3 Panther image and Xcode Tools 1.5 CD in $W"
