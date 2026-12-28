#!/bin/sh
# Fetch AIX PS/2 1.3 (3.5", 1992): archive.org item operating-systems-all
# holds "IBM AIX-PS2 1.3 (3.5).7z" (95 floppy images and a misc/ set),
# unpacked into $GORK_VM/aixps2/media/IBM AIX-PS2 1.3 (3.5)/.  Also
# fetches 86Box 6.0 and its ROM set (GitHub 86Box/86Box, 86Box/roms v6.0),
# unpacked into .../86box.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
. "$here/../lib/vm.sh"
W=$(vm_root aixps2)
D=$W/dl
M=$W/media
B=$W/86box
mkdir -p "$D" "$M" "$B" "$W/img" "$W/vm/nvr" "$W/xfer" "$W/shots" "$W/tools"

vm_fetch "https://archive.org/download/operating-systems-all/IBM%20AIX-PS2%201.3%20(3.5).7z" \
    "$D/aix13.7z" \
    b114f2668876352fc52ec9004eb75c16ffb1bf11e17d932fae8bd56ec70729eb
vm_fetch "https://github.com/86Box/86Box/releases/download/v6.0/86Box-Linux-x86_64-b9001.AppImage" \
    "$D/86Box.AppImage" \
    535d3c329f8c32b601103970c86d80aa80298f345452c3524ea2f433624727a4
vm_fetch "https://github.com/86Box/roms/archive/refs/tags/v6.0.zip" \
    "$D/roms.zip" \
    c0236ab19216d2cc8126222f4ba0cf3cfadd5161e56a38a43387a56f909463d4

if [ ! -d "$M/IBM AIX-PS2 1.3 (3.5)" ]; then
    echo "vm: unpacking the AIX PS/2 1.3 floppy set (17 MB 7z)"
    rm -rf "$M/IBM AIX-PS2 1.3 (3.5)"
    if command -v 7z >/dev/null 2>&1; then
        7z x -y -o"$M" "$D/aix13.7z" >/dev/null
    else
        VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
        if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
            podman build -q -t "$VM_IMAGE" -f "$here/../86box/Containerfile" "$here/../86box" >/dev/null
        fi
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            7z x -y -o/vm/media /vm/dl/aix13.7z >/dev/null
    fi
fi
[ -f "$M/IBM AIX-PS2 1.3 (3.5)/Boot_(ESDI)_01.img" ] || \
    vm_die "the AIX PS/2 1.3 floppy set did not unpack into $M"

if [ ! -x "$B/squashfs-root/AppRun" ]; then
    echo "vm: unpacking 86Box 6.0 (AppImage)"
    rm -rf "$B/squashfs-root"
    chmod +x "$D/86Box.AppImage"
    (cd "$B" && "$D/86Box.AppImage" --appimage-extract >/dev/null)
fi
if [ ! -d "$B/roms/roms-6.0" ]; then
    echo "vm: unpacking the 86Box v6.0 ROM set"
    rm -rf "$B/roms"
    mkdir -p "$B/roms"
    if command -v unzip >/dev/null 2>&1; then
        unzip -q "$D/roms.zip" -d "$B/roms"
    else
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            unzip -q /vm/dl/roms.zip -d /vm/86box/roms
    fi
fi
echo "AIX PS/2 1.3 media in $W"
