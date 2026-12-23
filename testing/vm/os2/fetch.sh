#!/bin/sh
# Fetch the OS/2 Warp 4.52 CP2 Refresh media (two ISOs in one archive.org
# 7z), the EMX 0.9d fix 04 toolchain zips (SourceForge project emx) and
# PDCurses 3.4 (SourceForge project pdcurses) into $GORK_VM/os2/dl.
#
# cd1.iso is the boot/companion CD (mcp2-refresh-boot-en.iso), cd2.iso
# the installation CD (mcp2-refresh-install-en.iso); the installer needs
# both: it boots cd1 and copies the files from cd2.  The EMX zips unpack
# to emx/... and go into the root of C: (C:\EMX, C:\BIN, ...), as
# docs/build/os2.md says.  bsddev.zip has the socket headers (netdb.h,
# sys/socket.h, netinet/in.h); it is not in that list but without it gork
# does not compile.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-os2-qemu}
. "$here/../lib/vm.sh"
W=$(vm_root os2)
D=$W/dl
mkdir -p "$D/emx" "$W/xfer" "$W/shots" "$W/tools"

vm_fetch "https://archive.org/download/ibm-os-2-warp-4.52-14.089-w-4-cp-2-refresh-2002-04-iso.-7z/IBM%20OS2%20Warp%204.52%20(14.089_W4)%20(CP%202%20Refresh)%20(2002-04)%20(ISO).7z" \
    "$D/warp452.7z" \
    958510d1813c99fdbfee534499d8b3b658650fb082fac8059e07a3cc94d5662d

if [ ! -f "$D/cd1.iso" ] || [ ! -f "$D/cd2.iso" ]; then
    echo "vm: extracting the two Warp 4.52 ISOs (603 MB 7z)"
    rm -rf "$D/iso"
    mkdir -p "$D/iso"
    if command -v 7z >/dev/null 2>&1; then
        7z x -y -o"$D/iso" "$D/warp452.7z" >/dev/null
    else
        case $(vm_mode) in
        podman)
            podman image exists "$VM_IMAGE" 2>/dev/null || {
                echo "vm: building $VM_IMAGE"
                podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
            }
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
                7z x -y -o/vm/dl/iso /vm/dl/warp452.7z >/dev/null ;;
        *) vm_die "no 7z on the host and no podman to unpack warp452.7z" ;;
        esac
    fi
    find "$D/iso" -name 'mcp2-refresh-boot-en.iso' -exec mv {} "$D/cd1.iso" \;
    find "$D/iso" -name 'mcp2-refresh-install-en.iso' -exec mv {} "$D/cd2.iso" \;
    rm -rf "$D/iso"
fi
check() {
    got=$(sha256sum "$1" | awk '{print $1}')
    [ "$got" = "$2" ] || vm_die "$1: sha256 $got, expected $2"
}
check "$D/cd1.iso" de96396b8ad5e7f9a618df498a6d1f585235c8230b4eef2f66baf5c0bea8ded2
check "$D/cd2.iso" 0eeae34bb1edc38cd875206b6c8a8206fb505f843d83a06fc603d17590eadb98

SF=https://sourceforge.net/projects/emx/files/emx/0.9d-fix04
vm_fetch "$SF/emxrt.zip/download" "$D/emx/emxrt.zip" \
    770754760da90c23dd94fc5d56342413b7929865e3f555eee06a9863ec2fef72
vm_fetch "$SF/emxdev1.zip/download" "$D/emx/emxdev1.zip" \
    559b83890a5aaf0d32ef831aa7c4cfedeafeb14eec0b89270bf44584767aa880
vm_fetch "$SF/emxdev2.zip/download" "$D/emx/emxdev2.zip" \
    c4e8657a9f1bb72447a2ae957c3098e51f5b53c0666e7a6dfcc0b91a337764b9
vm_fetch "$SF/gnudev1.zip/download" "$D/emx/gnudev1.zip" \
    6c3703415e30b298ada53e27cbb19017ddcf06f8c46a9ce711212471782e9749
vm_fetch "$SF/gnudev2.zip/download" "$D/emx/gnudev2.zip" \
    5bdcd0b1cf4e26e03e2e8917298f3242c5f333a19d454ba1123286c686517904
vm_fetch "$SF/bsddev.zip/download" "$D/emx/bsddev.zip" \
    f9567485f8380b60947ba2bc751ddbd01559de1aad681e8bc198b172a570a506
vm_fetch "$SF/emxfix04.zip/download" "$D/emx/emxfix04.zip" \
    371ffc9b6282af8d207f77c18fb009914363ee7b2d724d935a55d69c4ec7163e

vm_fetch "https://sourceforge.net/projects/pdcurses/files/pdcurses/3.4/PDCurses-3.4.tar.gz/download" \
    "$D/PDCurses-3.4.tar.gz" \
    46ad8fd439e71d44819ea884d775ccbf653b9f8b1f7a418a0cce3a510aa2e64b
[ -d "$D/PDCurses-3.4" ] || tar xzf "$D/PDCurses-3.4.tar.gz" -C "$D"

echo "OS/2 Warp 4.52 media in $D"
