#!/bin/sh
# Fetch the Dell UNIX System V Release 4.0 Issue 2.2 (1992) floppy
# images into $GORK_VM/svr4/dl and unpack its Floppy Images into
# $GORK_VM/svr4/dfd.
#
# The media is the WinWorld item "DELL Unix System V Release 4.0 Issue
# 2.2 (1992) (3.5-1.44mb) (Tape cpio)" (the tape images have every LF
# turned into CRLF and are not used).  The download page gives the
# mirror link; the 7z is sha256-pinned and the floppy images are
# extracted flattened with 7z from the QEMU container.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root svr4)
D=$W/dl
mkdir -p "$D" "$W/dfd" "$W/xfer"
page=https://winworldpc.com/download/4897cae9-8ccc-11ee-b57b-0200008a0da4
sha=91f8af17c84378e57de82a43b5bd4870ee1b2bd6b21c1c4046ff860a66635f83
if [ ! -f "$D/dell22.7z" ]; then
    from=$(curl -fsL "$page" | grep -o '/download/4897[^"]*/from/[^"]*' | head -1)
    [ -n "$from" ] || vm_die "no WinWorld mirror link on $page"
    vm_fetch "https://winworldpc.com$from" "$D/dell22.7z" "$sha"
else
    vm_fetch "" "$D/dell22.7z" "$sha"
fi
if [ ! -f "$W/dfd/boot.img" ] || [ "$D/dell22.7z" -nt "$W/dfd/boot.img" ]; then
    if command -v 7z >/dev/null 2>&1; then
        7z e -y -o"$W/dfd" "$D/dell22.7z" '*/Floppy Images/*.img' >/dev/null
    else
        vm_image
        podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
            7z e -y -o/vm/dfd /vm/dl/dell22.7z '*/Floppy Images/*.img' >/dev/null
    fi
fi
echo "Dell Unix SVR4 floppies in $W/dfd"
