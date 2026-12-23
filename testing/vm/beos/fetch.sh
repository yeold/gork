#!/bin/sh
# Fetch the BeOS 5 PE Max Edition 2.1 CD, the ``ftp.Be.com`` snapshot CD
# (for DevTools.zip) and ncurses 5.9, and unpack the images from the CDs.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root beos)
D=$W/dl
mkdir -p "$D" "$W/xfer"

vm_fetch "https://archive.org/download/Beos5.0screen/BeOs%205%20PE.iso" \
    "$D/max.iso" 803bf8ba8e2b1a4c0f5a4c38c3bd79ea561e142aa3739ac9a75b09434d3f2074
vm_fetch "https://archive.org/download/ftp.Be.com_5-12-2001/ftp.Be.com_5-12-2001.iso" \
    "$D/ftp.Be.com.iso" ""
got=$(sha1sum "$D/ftp.Be.com.iso" | awk '{print $1}')
[ "$got" = b4529843fea313d12d1a91b8aa35dda3677050fe ] || \
    vm_die "$D/ftp.Be.com.iso: sha1 $got, expected b4529843fea313d12d1a91b8aa35dda3677050fe"
vm_fetch "https://invisible-mirror.net/archives/ncurses/ncurses-5.9.tar.gz" \
    "$D/ncurses-5.9.tar.gz" 9046298fb440324c9d4135ecea7879ffed8546dd1b58e59430ea07a4633f563b

sevenz() {
    if command -v 7z >/dev/null 2>&1; then
        7z "$@"
    else
        vm_image
        podman run --rm -v "$D:/d:z" "$VM_IMAGE" 7z "$@"
    fi
}

echo "== unpack the Max CD"
sevenz x -y -o/d /d/max.iso BeOS5PEMaxEditionV21.img floppyP4.img >/dev/null
[ -f "$D/BeOS5PEMaxEditionV21.img" ] && mv "$D/BeOS5PEMaxEditionV21.img" "$D/max.img"

echo "== unpack DevTools.zip from the ftp.Be.com CD"
sevenz x -y -o/d /d/ftp.Be.com.iso BeOS5-DevTools.zip >/dev/null
[ -f "$D/BeOS5-DevTools.zip" ] && mv "$D/BeOS5-DevTools.zip" "$D/devtools.zip"

python3 "$here/img.py" "$D"
echo "BeOS media in $D"
