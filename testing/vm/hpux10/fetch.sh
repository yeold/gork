#!/bin/sh
# Fetch the HP-UX 10.20 installation media into $GORK_VM/hpux10/dl.
#
# The 1996 Install-and-Core CD and the July 1997 ACE CD find no disk on
# QEMU's B160L (no driver for its 53C895A).  The 1998 CD from the
# archive.org item hpux_20200510 (part B3782-10456, installer rev 10.3)
# works: install and core OS in one image.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root hpux10)
D=$W/dl
mkdir -p "$D" "$W/xfer"
vm_fetch "https://archive.org/download/hpux_20200510/cd1.iso" \
    "$D/cd1-2020.iso" \
    488c4d9a4dee4e35724e634b5c35422ae0b9c0be79e9c124872137835a5b901d
echo "HP-UX 10.20 media in $D"
