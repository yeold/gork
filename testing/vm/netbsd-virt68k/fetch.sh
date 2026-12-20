#!/bin/sh
# Fetch NetBSD 11.0 virt68k: the GENERIC kernel, the install ramdisk, and
# the sets gork needs (base, etc, misc, text, comp, kern-GENERIC), all
# checked against NetBSD's own SHA512 files.  Into $GORK_VM/netbsd-virt68k:
# dl/ (kernel, ramdisk) and xfer/sets/ (the sets, served to the installer).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root netbsd-virt68k)
D=$W/dl
mkdir -p "$D" "$W/xfer/sets"
BASE=https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.0/virt68k

# vm_get URL DIR SHA512FILE NAME: download to DIR unless the sha512 in
# SHA512FILE matches ("SHA512 (NAME) = hex", the format NetBSD uses).
vm_get() {
    url=$1 dir=$2 sumfile=$3 name=$4
    want=$(awk -v n="$name" '$1 == "SHA512" && $2 == "(" n ")" { print $4 }' "$sumfile" 2>/dev/null)
    [ -n "$want" ] || vm_die "no SHA512 for $name in $sumfile"
    if [ ! -e "$dir/$name" ] || ! printf '%s  %s\n' "$want" "$dir/$name" | sha512sum -c - >/dev/null 2>&1; then
        echo "fetching $name"
        curl -sSfL -o "$dir/$name" "$url" || vm_die "cannot download $url"
        printf '%s  %s\n' "$want" "$dir/$name" | sha512sum -c - >/dev/null 2>&1 \
            || vm_die "$name: SHA512 mismatch"
    fi
}

curl -sSfL -o "$D/kernel.SHA512" "$BASE/binary/kernel/SHA512"
vm_get "$BASE/binary/kernel/netbsd-GENERIC.gz" "$D" "$D/kernel.SHA512" netbsd-GENERIC.gz
if [ ! -f "$D/netbsd-GENERIC" ]; then
    gzip -dc "$D/netbsd-GENERIC.gz" > "$D/netbsd-GENERIC"
fi

curl -sSfL -o "$D/ramdisks.SHA512" "$BASE/installation/ramdisks/SHA512"
vm_get "$BASE/installation/ramdisks/inst-ramdisk.fs" "$D" "$D/ramdisks.SHA512" inst-ramdisk.fs

curl -sSfL -o "$W/xfer/sets/SHA512" "$BASE/binary/sets/SHA512"
for s in base etc misc text comp kern-GENERIC; do
    vm_get "$BASE/binary/sets/$s.tgz" "$W/xfer/sets" "$W/xfer/sets/SHA512" "$s.tgz"
done
echo "NetBSD 11.0 virt68k media in $W"
