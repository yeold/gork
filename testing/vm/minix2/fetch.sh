#!/bin/sh
# Fetch the standard Minix 2.0.4 (i386) installation media into
# $GORK_VM/minix2/dl and make the boot floppy image.
#
# The i386 sets from minix1.woodhull.com/current/2.0.4: ROOT.MNX and
# USR.MNX (the installation floppies), USR.TAZ (the /usr binaries, with
# the 386 ACK compiler), NET.TAZ (inet, tcpd, dhcpd, urlget and the
# kernel in /minix/2.0.4) and SYS.TAZ (/usr/include and the sources).
# boot144.img is ROOT.MNX zero-padded to 1.44 MB: the floppy the boot
# monitor is started from (QEMU's floppy driver loses the last block
# of every cylinder, so nothing else is read from a floppy).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root minix2)
D=$W/dl
mkdir -p "$D" "$W/xfer"
base=http://minix1.woodhull.com/current/2.0.4
vm_fetch "$base/i386/ROOT.MNX" "$D/ROOT.MNX" \
    f7fcafb3c32d95b136fb43302605eb95e4231e5daa73244fac456ab013cbe9c8
vm_fetch "$base/i386/USR.MNX" "$D/USR.MNX" \
    c5a9b0e8cd6afe8322bf14d2a00dea193668dfb0b329d057f5b97ecb7f7ea465
vm_fetch "$base/i386/USR.TAZ" "$D/USR.TAZ" \
    4786b2c9e227cc9ac51e35cae83f159bc6c4bd02f3966180fb370f7eb03c2235
vm_fetch "$base/i386/NET.TAZ" "$D/NET.TAZ" \
    68d5a7e4ea7c808be58c6619a9e0ee19e0b028e8a6a2c842545afb6b041c64a2
vm_fetch "$base/src/SYS.TAZ" "$D/SYS.TAZ" \
    7cdab3fd021ea1c18a4584b65bb84a63ea97890052872b866baebc311b9a9f4a
if [ ! -f "$W/boot144.img" ] || [ "$D/ROOT.MNX" -nt "$W/boot144.img" ]; then
    cp "$D/ROOT.MNX" "$W/boot144.img.part"
    dd if=/dev/zero bs=1 count=983040 >> "$W/boot144.img.part" 2>/dev/null
    mv "$W/boot144.img.part" "$W/boot144.img"
fi
echo "Minix 2.0.4 media in $D, boot floppy $W/boot144.img"
