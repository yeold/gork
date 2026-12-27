#!/bin/sh
# Fetch the OS/2 Warp 3.0 Connect (Blue Spine) media (WinWorld 7z:
# Installation.iso, BonusPak.iso and the two boot floppies), the EMX 0.9d
# fix 04 toolchain zips (SourceForge project emx), PDCurses 3.4
# (SourceForge project pdcurses), and the PCNTND.OS2/.NIF PCnet NDIS
# driver from the OS/2 Warp 4.52 installation CD.
#
# Warp 3 Connect's own NE2000 driver (DETNE2.SYS / Eagle NE2000plus) says
# "Ethernet board not found" on QEMU's ne2k_isa, so the recipe uses the
# PCnet card with Warp 4.52's PCNTND driver instead.  Only those two
# files are taken from the Warp 4.52 7z (pinned sha256 of the archive and
# of the extracted files).
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-os2w3-qemu}
. "$here/../lib/vm.sh"
W=$(vm_root os2w3)
D=$W/dl
mkdir -p "$D/emx" "$D/pcntnd" "$W/xfer" "$W/shots" "$W/tools" "$W/fix"

vm_fetch "https://winworldpc.com/download/404212c3-be18-c39a-11c3-a4e284a2c3a5/from/c39ac2af-c381-c2bf-1b25-11c3a4e284a2" \
    "$D/warp3connect.7z" \
    30b8fff55edafd5c4ad24cf6eed478e7610093d7b2c262e3dd27f94213b63860

if [ ! -f "$D/Installation.iso" ] || [ ! -f "$D/BonusPak.iso" ] || \
   [ ! -f "$D/Disk0.img" ] || [ ! -f "$D/Disk1.img" ]; then
    echo "vm: extracting the Warp 3 Connect ISOs and boot floppies (438 MB 7z)"
    rm -rf "$D/iso"
    mkdir -p "$D/iso"
    if command -v 7z >/dev/null 2>&1; then
        7z x -y -o"$D/iso" "$D/warp3connect.7z" >/dev/null
    else
        case $(vm_mode) in
        podman)
            if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
                echo "vm: building $VM_IMAGE"
                podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
            fi
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
                7z x -y -o/vm/dl/iso /vm/dl/warp3connect.7z >/dev/null ;;
        *) vm_die "no 7z on the host and no podman to unpack warp3connect.7z" ;;
        esac
    fi
    find "$D/iso" -name 'Installation.iso' -exec mv {} "$D/Installation.iso" \;
    find "$D/iso" -name 'BonusPak.iso' -exec mv {} "$D/BonusPak.iso" \;
    find "$D/iso" -name 'Disk0.img' -exec mv {} "$D/Disk0.img" \;
    find "$D/iso" -name 'Disk1.img' -exec mv {} "$D/Disk1.img" \;
    rm -rf "$D/iso"
fi
check() {
    got=$(sha256sum "$1" | awk '{print $1}')
    [ "$got" = "$2" ] || vm_die "$1: sha256 $got, expected $2"
}
check "$D/Installation.iso" 0626c0664e0991e314e9d0c0955b19d2825cc4c7adf980047822bee88378d40e
check "$D/BonusPak.iso" 3bc359eaa984a61e8bfa9380ca3aaab7a3c1ee35bafb205ba66562e322743398
check "$D/Disk0.img" 74bf9b0b53bf2600420937dacc3e27594b0f0f2ffa9b14ae87dbb9b8926b7c9a
check "$D/Disk1.img" dcec441232d4996ab3a6432651f9d2a298f6cf6fbeeadc75cb1bda2f9da61494

# PCNTND.OS2/.NIF from Warp 4.52's installation CD (cd2.iso, /cid/nifs/macs)
if [ ! -f "$D/pcntnd/PCNTND.OS2" ] || [ ! -f "$D/pcntnd/PCNTND.NIF" ]; then
    vm_fetch "https://archive.org/download/ibm-os-2-warp-4.52-14.089-w-4-cp-2-refresh-2002-04-iso.-7z/IBM%20OS2%20Warp%204.52%20(14.089_W4)%20(CP%202%20Refresh)%20(2002-04)%20(ISO).7z" \
        "$D/warp452.7z" \
        958510d1813c99fdbfee534499d8b3b658650fb082fac8059e07a3cc94d5662d
    echo "vm: extracting pcntnd.os2/.nif from the Warp 4.52 installation CD"
    rm -rf "$D/w452"
    mkdir -p "$D/w452"
    if command -v 7z >/dev/null 2>&1; then
        7z x -y -o"$D/w452" "$D/warp452.7z" >/dev/null
        7z x -y -o"$D/w452/x" "$(find "$D/w452" -name 'mcp2-refresh-install-en.iso')" \
            'cid/nifs/macs/pcntnd.os2' 'cid/nifs/macs/pcntnd.nif' >/dev/null
    else
        case $(vm_mode) in
        podman)
            if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
                echo "vm: building $VM_IMAGE"
                podman build -q -t "$VM_IMAGE" -f "$here/Containerfile" "$here" >/dev/null
            fi
            podman run --rm -v "$W:/vm:z" "$VM_IMAGE" sh -c \
                '7z x -y -o/vm/dl/w452 /vm/dl/warp452.7z >/dev/null &&
                 7z x -y -o/vm/dl/w452/x "$(find /vm/dl/w452 -name mcp2-refresh-install-en.iso)" cid/nifs/macs/pcntnd.os2 cid/nifs/macs/pcntnd.nif >/dev/null' ;;
        *) vm_die "no 7z on the host and no podman to unpack warp452.7z" ;;
        esac
    fi
    find "$D/w452" -iname 'pcntnd.os2' -exec cp {} "$D/pcntnd/PCNTND.OS2" \;
    find "$D/w452" -iname 'pcntnd.nif' -exec cp {} "$D/pcntnd/PCNTND.NIF" \;
    rm -rf "$D/w452" "$D/warp452.7z"
fi
check "$D/pcntnd/PCNTND.OS2" 90743b086090dbd4beb7d72398bb24510e5def63e05336e6b0b52b0edb645747
check "$D/pcntnd/PCNTND.NIF" ad1b68fa2686fc3891e69af4ccdc39f533ae797552d940cf9649e577dbc32d81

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

echo "OS/2 Warp 3 Connect media in $D"
