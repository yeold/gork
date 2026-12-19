#!/bin/sh
# Cross-build gork for Nugget Linux 68K (uClinux on a Macintosh Plus, SE or
# Classic: 68000, no MMU, uClibc-ng), and pack it as
# OUT/gork-<version>-nugget.zip: the flat binary `gork`, a sample gork.conf
# and the docs.
#
# Needs a Nugget Linux cross toolchain built by crosstool-ng: the
# m68k-macplus-uclinux-uclibc- gcc, binutils, elf2flt and flthdr from
# github.com/ActionRetro/nugget-linux (docker/build-toolchain.sh).  Point
# NUGGET_TC at that toolchain's prefix directory (the one holding bin/), or
# name the compiler's directory in PATH.  NUGGET_SYSROOT names the
# thread-free BusyBox sysroot (their work/sysroot-bb, built by
# docker/build-uclibc.sh) if the toolchain's own sysroot is not used.
# NUGGET_CC, NUGGET_FLTHDR and NUGGET_SYSROOT override the found ones.
#
#   sh nuggetbuild.sh [OUT] [WORK]
set -eu
OUT=${1:-out}
WORK=${2:-/tmp/gork-nugget}

if [ -n "${NUGGET_CC:-}" ]; then
    CC=$NUGGET_CC
elif [ -n "${NUGGET_TC:-}" ]; then
    CC=$NUGGET_TC/bin/m68k-macplus-uclinux-uclibc-gcc
else
    CC=$(command -v m68k-macplus-uclinux-uclibc-gcc || true)
fi
if [ -z "$CC" ] || [ ! -x "$CC" ]; then
    echo "nuggetbuild.sh: no Nugget toolchain (set NUGGET_TC or NUGGET_CC;" \
         "see docs/build/nugget.md)" >&2
    exit 1
fi

if [ -z "${NUGGET_FLTHDR:-}" ]; then
    d=$(dirname "$CC")
    for f in "$d/m68k-macplus-uclinux-uclibc-flthdr" "$d/flthdr" \
             "$d"/../bin/*flthdr; do
        [ -x "$f" ] && { NUGGET_FLTHDR=$f; break; }
    done
fi
if [ -z "${NUGGET_FLTHDR:-}" ] || [ ! -x "$NUGGET_FLTHDR" ]; then
    echo "nuggetbuild.sh: no flthdr beside $CC (set NUGGET_FLTHDR)" >&2
    exit 1
fi
FLTHDR=$NUGGET_FLTHDR
SYSROOT=${NUGGET_SYSROOT:-}
SYSFLAGS=
[ -n "$SYSROOT" ] && SYSFLAGS="--sysroot=$SYSROOT"

mkdir -p "$OUT" "$WORK"
OUT=$(cd "$OUT" && pwd)
WORK=$(cd "$WORK" && pwd)
B=$(mktemp -d "$WORK/build.XXXXXX")
trap 'rm -rf "$B"' EXIT

ver=$(sed -n 's/^AC_INIT(\[gork\], \[\(.*\)\])/\1/p' configure.ac)
gver=$(sh version.sh)

# One flat binary: -msep-data puts data through a5, -elf2flt makes the bFLT
# header, and -move-rodata keeps the read-only strings out of the block
# that data+bss+stack share on a no-MMU machine.  The -u options keep the
# 68k multiply and divide helpers from libgcc, as Nugget's own binaries do.
CFLAGS="-std=gnu89 -pedantic -Wall -W -Os -m68000 -msep-data -fno-common
    -ffunction-sections -fdata-sections -DGORK_NUGGET
    -DGORK_VERSION=\"$gver\" $SYSFLAGS"
LDFLAGS="-m68000 -msep-data -Wl,-elf2flt -Wl,-move-rodata
    -Wl,--gc-sections -Wl,-u,__mulsi3,-u,__divsi3,-u,__udivsi3
    -Wl,-u,__modsi3,-u,__umodsi3 $SYSFLAGS"

LM=-lm
if [ -n "$SYSROOT" ] && [ ! -f "$SYSROOT/usr/lib/libm.a" ] && \
   [ ! -f "$SYSROOT/lib/libm.a" ]; then
    LM=
fi

for f in main relay cJSON/cJSON; do
    $CC $CFLAGS -I. -IcJSON -c "$f.c" -o "$B/$(basename "$f").o"
done
$CC $LDFLAGS -o "$B/gork" "$B/main.o" "$B/relay.o" "$B/cJSON.o" $LM

# The flat loader gives a program one contiguous power-of-two block for
# its data, bss and stack: under 32 KB (31744 bytes) it needs only 32 KB,
# which is what starts while a 4 MB machine is fragmented.
$FLTHDR -s 8192 "$B/gork" >/dev/null
hdr=$($FLTHDR "$B/gork")
ds=$(echo "$hdr" | awk '/Data Start:/ { print $3 }')
be=$(echo "$hdr" | awk '/BSS End:/    { print $3 }')
st=$(echo "$hdr" | awk '/Stack Size:/ { print $3 }')
per=$(($be - $ds + $st))
echo "nugget: $(echo "$hdr" | awk '/Data Start:|Data End:|BSS End:|Stack Size:/ { gsub(/ +/, " "); printf "%s%s", sep, $0; sep = ", " }')"
if [ "$per" -gt 31744 ]; then
    echo "nuggetbuild.sh: gork needs $per bytes of data+bss+stack: over 32 KB" >&2
fi

cp README.md LICENSE "$B/"
cp docs/build/nugget.md "$B/BUILD.md"
cat > "$B/gork.conf" <<'CNF'
# gork on Nugget Linux: copy to /tmp/.gork.conf (the rootfs is read-only),
# chmod 600 /tmp/.gork.conf, and export GORK_CONFIG=/tmp/.gork.conf.
relay = 10.0.2.2:8443
api_key =
model = claude-sonnet-4-5
CNF

rm -f "$OUT/gork-$ver-nugget.zip"
if command -v zip >/dev/null 2>&1; then
    (cd "$B" && zip -q "$OUT/gork-$ver-nugget.zip" gork gork.conf \
        README.md LICENSE BUILD.md)
else
    (cd "$B" && python3 -m zipfile -c "$OUT/gork-$ver-nugget.zip" \
        gork gork.conf README.md LICENSE BUILD.md)
fi
echo "$OUT/gork-$ver-nugget.zip"
