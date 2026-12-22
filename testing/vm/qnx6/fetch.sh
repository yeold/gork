#!/bin/sh
# Fetch the QNX Momentics 6.2.1 Non-Commercial Edition CD from archive.org.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root qnx6)
D=$W/dl
mkdir -p "$D" "$W/xfer"
vm_fetch "https://archive.org/download/qnx_momentics_6.2.1/qnxnc621.iso" \
    "$D/qnx621.iso" \
    fbd3d0da65de6b1283d985fe4354514bb01410bdc0b10d19e07348733eb9f3b9
echo "QNX 6.2.1 media in $D"
