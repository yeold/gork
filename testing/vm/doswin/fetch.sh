#!/bin/sh
# Fetch the media for the DOS/Windows VMs into $W (default
# ~/.cache/gork-vm/doswin, or $GORK_VM/doswin):
#
#   fetch.sh base       FreeDOS 1.3 and its packet drivers, MS-DOS 6.22
#                       disk 1, DR-DOS 7.03 disk 1 (the dostest.py base)
#   fetch.sh win        the Windows CDs on archive.org (about 4 GB):
#                       98 SE, 95 OSR2, the first 95, NT 3.51, NT 4.0,
#                       2000, XP SP3
#   fetch.sh all        both
#
# WinWorldPC media (MS-DOS 3.30/4.01/6.22 full sets, Windows 1.04, 2.03,
# 2.11, 3.0, 3.1, NT 3.1, Me OEM) are not fetched: archive.org's copies
# carry the SHA-1s checked here, WinWorldPC serves .7z files behind
# changing download pages.  Put those files where README.md says and check
# them against the SHA-256s in README.md.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root doswin)
which=${1:-base}

get() {     # get DEST URL SHA256
    f=$W/$1
    [ -f "$f" ] && { echo "$3  $f" | sha256sum -c - >/dev/null; echo "have $1"; return; }
    mkdir -p "$(dirname "$f")"
    echo "fetch $1"
    curl -fsSL --retry 3 -o "$f.part" "$2"
    echo "$3  $f.part" | sha256sum -c - >/dev/null
    mv "$f.part" "$f"
}

get1() {    # get1 DEST URL SHA1 (archive.org metadata only gives SHA-1)
    f=$W/$1
    [ -f "$f" ] && { echo "$3  $f" | sha1sum -c - >/dev/null; echo "have $1"; return; }
    mkdir -p "$(dirname "$f")"
    echo "fetch $1"
    curl -fsSL --retry 3 -o "$f.part" "$2"
    echo "$3  $f.part" | sha1sum -c - >/dev/null
    mv "$f.part" "$f"
}

base() {
    # The same files and hashes testing/dostest.py downloads itself.
    FD=https://www.ibiblio.org/pub/micro/pc-stuff/freedos/files
    get dostest/FD13-FloppyEdition.zip \
        "$FD/distributions/1.3/official/FD13-FloppyEdition.zip" \
        75a4e11a7fce6f124e20927b3022b4b715a2a3f7324c5f5bfea42d90d80eb072
    get dostest/crynwr.zip \
        "$FD/repositories/1.3/net/crynwr.zip" \
        fd18758586d3efa7cf9cd9a69f3b61a79f2d5d5f46a97cc781a66bd28a5b5ec2
    get dostest/ipxodi-2.zip \
        https://mirrors.lug.mtu.edu/idgames/utils/network/ipxodi-2.zip \
        32f780d6a5f7ed2d017b0882ec17365bbdfb3a92190f7422c23d8d62211e141e
    get dostest/odipkt24.zip \
        https://sunsite2.icm.edu.pl/pub/novell/drivers/odipkt24.zip \
        a9a64ec2e590a08400aa3eddef67d453301e49a67994686419e8f799d784523f
    get dostest/jemm.zip \
        "$FD/repositories/1.3/base/jemm.zip" \
        ee1993dbbc736041f802370e8a15220304f03b522765827d65e937e285e4e341
    # dostest.py boots these as GORK_DOS_FLOPPY: install disk 1 of each.
    get dostest/msdos622-1.img \
        'https://archive.org/download/disk-1_202101/MS-DOS%206.22%20Install%20Diskettes/Disk1.img' \
        b88030401122d234ea6aafba3cfed7de2b7b1782700a67be5498edca6f9fec5d
    # DR-DOS 7.03's first 1474560 bytes of DISK01.144.
    if [ ! -f "$W/dostest/drdos703-1.img" ]; then
        mkdir -p "$W/dostest"
        echo "fetch dostest/drdos703-1.img"
        curl -fsSL --retry 3 -o "$W/drdos01.part" \
            'https://archive.org/download/drdos-703/DISK01.144'
        echo "a4f92b7de735b228a7bc29ce29cc93b11e984939  $W/drdos01.part" | sha1sum -c - >/dev/null
        head -c 1474560 "$W/drdos01.part" > "$W/dostest/drdos703-1.img"
        rm -f "$W/drdos01.part"
        echo "dad789f8e5dbc0e607205bc7085897929fef864eee8e97b3edf28585ea177265  $W/dostest/drdos703-1.img" | sha256sum -c - >/dev/null
    else
        echo "dad789f8e5dbc0e607205bc7085897929fef864eee8e97b3edf28585ea177265  $W/dostest/drdos703-1.img" | sha256sum -c - >/dev/null
        echo "have dostest/drdos703-1.img"
    fi
}

win() {
    # archive.org's file entries carry SHA-1, size and MD5, not SHA-256.
    get1 w98.iso \
        'https://archive.org/download/windows-98-se-isofile/Windows%2098%20Second%20Edition.iso' \
        fa040cd3f7fd472e9612b1721bc72d7b82538450
    get1 95/w95.iso \
        'https://archive.org/download/win-95-osr-2/Win95%20OSR2.ISO' \
        9df2bed9ec22e7e3591eada39051349bfa142055
    get1 95a/cd.iso \
        'https://archive.org/download/win95_202004/Win95.iso' \
        30bcb51d56f63a3ae8946075adbc4270352d0f52
    get1 nt351/nt351.iso \
        'https://archive.org/download/ntwks351_iso/NTWKS351.iso' \
        4d3a89640d64b0dbaed4174ff6924f59934f97f6
    get1 nt4/nt4.iso \
        'https://archive.org/download/WindowsNTWorkstation4_201708/Windows%20NT%204.iso' \
        7061f78c7c5524a19c38e9a5e7c69a79f21920de
    get1 2k/cd.iso \
        'https://archive.org/download/win2kproiso/Windows%202000%20Professional.ISO' \
        d0b0ad044a5c7cb62553301f8c5ec19a9c636223
    get1 xp/cd.iso \
        'https://archive.org/download/WinXPProSP3x86/en_windows_xp_professional_with_service_pack_3_x86_cd_vl_x14-73974.iso' \
        66ac289ae27724c5ae17139227cbe78c01eefe40
}

case $which in
base) base ;;
win) win ;;
all) base; win ;;
*) vm_die "usage: fetch.sh [base|win|all]" ;;
esac
echo "media in $W"
