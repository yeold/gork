#!/bin/sh
# Fetch Debian's ready m68k VM (sid of 2025-04-30, kernel 6.12.25) into
# $GORK_VM/m68k: cdimage.debian.org's debian-m68k.tar.gz, unpacked.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root m68k)
mkdir -p "$W"
URL=https://cdimage.debian.org/cdimage/ports/vm/debian-m68k.tar.gz
# the file is dated 2025-04-30 on the mirror; sha256 checked 2026-10-19
SHA=a37342440a460b9ac05a0359e31a4b534e0c3f03f861de07686947229ed76377
vm_fetch "$URL" "$W/debian-m68k.tar.gz" "$SHA"
if [ ! -f "$W/debian-m68k/debian_m68k.qcow2" ]; then
    tar -C "$W" -xzf "$W/debian-m68k.tar.gz"
fi
echo "Debian m68k image: $W/debian-m68k/debian_m68k.qcow2"
