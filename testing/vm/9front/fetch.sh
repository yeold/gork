#!/bin/sh
# Fetch the 9front 11952 amd64 image into $GORK_VM/9front (default
# ~/.cache/gork-vm/9front): 9front-11952.amd64.qcow2.gz from 9front.org,
# unpacked to 9front.qcow2.  The image already uses the serial console
# (console=0 in its plan9.ini), which up.sh relies on.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root 9front)
mkdir -p "$W"
URL=http://9front.org/iso/9front-11952.amd64.qcow2.gz
# 9front publishes no checksums; this is the sha256 of the 11952 file
# (checked 2026-10-20).
SHA=3c1b57c4b609525e76cb0abac48bc657f71187fd3506674dba4e49b42141729c
vm_fetch "$URL" "$W/9front.amd64.qcow2.gz" "$SHA"
if [ ! -f "$W/9front.qcow2" ] || [ "$W/9front.amd64.qcow2.gz" -nt "$W/9front.qcow2" ]; then
    gzip -dc "$W/9front.amd64.qcow2.gz" > "$W/9front.qcow2.part"
    mv "$W/9front.qcow2.part" "$W/9front.qcow2"
fi
echo "9front image: $W/9front.qcow2"
