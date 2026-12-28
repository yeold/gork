#!/bin/sh
# Fetch the NeXTSTEP 3.3 for Intel media (archive.org: next-nextstep-3.3
# holds the install ISO and the four install/driver floppies;
# nextstep3-3dev holds developer.iso), 86Box 6.0 and its ROM set (GitHub
# 86Box/86Box, 86Box/roms v6.0), and the two source tarballs the guest
# builds: ncurses 4.2 (ftp.gnu.org) and mawk 1.3.3-20080909
# (invisible-island.net).  Everything is sha256-pinned; unpacked media goes
# into $GORK_VM/next33/media, the emulator into .../86box.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
. "$here/../lib/vm.sh"
W=$(vm_root next33)
D=$W/dl
M=$W/media
B=$W/86box
mkdir -p "$D" "$M" "$B" "$W/img" "$W/vm/nvr" "$W/xfer" "$W/shots" "$W/tools"

box_image() {
    if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
        echo "vm: building $VM_IMAGE"
        podman build -q -t "$VM_IMAGE" -f "$here/../86box/Containerfile" \
            "$here/../86box" >/dev/null
    fi
}

# next-nextstep-3.3: NeXT NEXTSTEP 3.3/ holds the ISO and floppies
N=https://archive.org/download/next-nextstep-3.3/NeXT%20NEXTSTEP%203.3
vm_fetch "$N/nextstep_3.3_intel.iso" "$M/nextstep_3.3_intel.iso" \
    3525538bdbab5b56c5a6fd4abb1570f1ee28ac7942b447ae6be76ed8643d4013
vm_fetch "$N/3.3_Boot_Disk.img" "$M/3.3_Boot_Disk.img" \
    fef58e073948c18eb4092acd25e15de31923aaaff2681ca19235e57d93343df9
vm_fetch "$N/3.3_Driver_Disk.img" "$M/3.3_Driver_Disk.img" \
    7bc87bc39bc37deba59cbc90c797a60e282e9ecae4508cd29dedccde4e1b05c4
vm_fetch "$N/3.3_Addl_Drivers.img" "$M/3.3_Addl_Drivers.img" \
    d9e6410d8946b53d7b51e17874b64ada03606c5c74f6d075b34ebd0f229504aa
vm_fetch "$N/3.3_Beta_Drivers.img" "$M/3.3_Beta_Drivers.img" \
    892fec7e3230540d908c7fd394cdd7568615f39a1f3255c1ea056eccbf13f917
vm_fetch "https://archive.org/download/nextstep3-3dev/developer.iso" \
    "$M/developer.iso" \
    c232e6b44465097ba075ddf93be6b60074ad2a4f8b2692259d6bdda9343e2b47
vm_fetch "https://github.com/86Box/86Box/releases/download/v6.0/86Box-Linux-x86_64-b9001.AppImage" \
    "$D/86Box.AppImage" \
    535d3c329f8c32b601103970c86d80aa80298f345452c3524ea2f433624727a4
vm_fetch "https://github.com/86Box/roms/archive/refs/tags/v6.0.zip" \
    "$D/roms.zip" \
    c0236ab19216d2cc8126222f4ba0cf3cfadd5161e56a38a43387a56f909463d4
vm_fetch "https://ftp.gnu.org/gnu/ncurses/ncurses-4.2.tar.gz" \
    "$D/ncurses-4.2.tar.gz" \
    b16d465f70697ed637556bffa510f6bbae4b315aeef543c77dd1ebb39a3cce7c
vm_fetch "https://invisible-island.net/archives/mawk/mawk-1.3.3-20080909.tgz" \
    "$D/mawk-1.3.3-20080909.tgz" \
    e5b2ee538d2d28bd4b54d08d21a374eca69c62c30b7b4a00b0e373829636196b

# An empty (placeholder) data ISO so 86Box finds the second CD at first
# boot; provision.sh replaces it with the real one.
if [ ! -f "$M/data.iso" ]; then
    rm -rf "$W/empty"
    mkdir -p "$W/empty"
    : > "$W/empty/.keep"
    if command -v genisoimage >/dev/null 2>&1; then
        genisoimage -quiet -V CDROM -o "$M/data.iso" "$W/empty"
    else
        QI=${VM_QEMU_IMAGE:-gork-vm-qemu}
        if ! podman image exists "$QI" 2>/dev/null; then
            podman build -q -t "$QI" -f "$here/../lib/Containerfile.qemu" "$here/../lib" >/dev/null
        fi
        podman run --rm -v "$W:/vm:z" "$QI" \
            genisoimage -quiet -V CDROM -o /vm/media/data.iso /vm/empty
    fi
    rm -rf "$W/empty"
fi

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
        case $(vm_mode) in
        podman)
            box_image
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
                unzip -q /vm/dl/roms.zip -d /vm/86box/roms ;;
        *) vm_die "no unzip on the host and no podman to unpack roms.zip" ;;
        esac
    fi
fi
echo "NeXTSTEP 3.3 media in $W"
