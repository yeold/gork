#!/bin/sh
# Fetch the OPENSTEP 4.2 Enterprise media (WinWorld 7z: User and Developer
# Intel ISOs and the four install/driver floppies), 86Box 6.0 and its ROM
# set (GitHub 86Box/86Box, 86Box/roms v6.0), and the two source tarballs
# the guest builds: ncurses 4.2 (ftp.gnu.org) and mawk 1.3.3-20080909
# (invisible-island.net).  Everything is sha256-pinned; unpacked media
# goes into $GORK_VM/openstep/media, the emulator into .../86box.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
. "$here/../lib/vm.sh"
W=$(vm_root openstep)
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

vm_fetch "https://winworldpc.com/download/41c5bee2-82ac-c2ac-18c3-9a11c3a4efbf/from/c39ac2af-c381-c2bf-1b25-11c3a4e284a2" \
    "$D/os42.7z" \
    3a6378bb7e0bb1c1d576b894e6708dc27eaf18e57dbb2b8ef0ce4d702b07210d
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

if [ ! -f "$M/Openstep-4.2-Intel-Developer.iso" ] || \
   [ ! -f "$M/Openstep-4.2-Intel-User.iso" ] || \
   [ ! -f "$M/4.2_Install_Disk.img" ]; then
    echo "vm: extracting the OPENSTEP 4.2 Enterprise ISOs and floppies (352 MB 7z)"
    rm -rf "$D/x"
    mkdir -p "$D/x"
    if command -v 7z >/dev/null 2>&1; then
        7z x -y -o"$D/x" "$D/os42.7z" >/dev/null
    else
        case $(vm_mode) in
        podman)
            box_image
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
                7z x -y -o/vm/dl/x /vm/dl/os42.7z >/dev/null ;;
        *) vm_die "no 7z on the host and no podman to unpack os42.7z" ;;
        esac
    fi
    find "$D/x" -type f \( -name '*.iso' -o -name '*.img' \) -exec mv {} "$M/" \;
    rm -rf "$D/x"
fi
check() {
    got=$(sha256sum "$1" | awk '{print $1}')
    [ "$got" = "$2" ] || vm_die "$1: sha256 $got, expected $2"
}
check "$M/Openstep-4.2-Intel-User.iso" b2b38021a6e169a1a614e5e7700655e1b77d35e3f7d1062aa3f760242a6b7d3d
check "$M/Openstep-4.2-Intel-Developer.iso" 968bf8ed84d764fdd12e2f9b92f4875dce62a468fb115262a1729b4bdf62c2b0
check "$M/4.2_Install_Disk.img" 58e391565c3dab98e01a8e5ff0c2a67ecbc67e0e5376a211a4a40761f20a238a
check "$M/4.2_Driver_Disk.img" 1a95c61b33ae2d5430541b080cd8e03f60e8ed66e02910617c127e65d5ad8f20
check "$M/4.2_Beta_Drivers_1.img" 66b3d1ff81655a3cdad1ef174b891deac9484ace506256b1dc9a191828df2fdb
check "$M/4.2_Beta_Drivers_2.img" fe79efd31fbe74bd81fdc373adec9557766894aad063340ae24c8ca9ac329ca2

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
if [ ! -f "$W/vm/fd0.img" ]; then
    dd if=/dev/zero of="$W/vm/fd0.img" bs=512 count=2880 2>/dev/null
fi
echo "OPENSTEP 4.2 media in $W"
