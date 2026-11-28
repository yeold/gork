#!/bin/sh
# Build gork for KolibriOS with the kos32-gcc cross toolchain, and write
# OUT/gork-<version>-kolibrios.zip: gork.kex, gork.cnf and a README.
#
# The toolchain is Egor00f/KolibriOS-gcc-toolchain-data's kos32-gcc 5.4.0
# (gcc for mingw32) with the newlib headers and libs from the kolibrios
# tree's contrib/sdk; KOS32 names a directory holding them already (see
# docs/build/kolibrios.md for the layout), and they are fetched into WORK
# otherwise.  Needs curl and 7z; run from the source tree:
#     sh kobuild.sh [OUT] [WORK]
#
# The zip at the end needs `zip` or python3: a slim container has python3
# and no zip, so the archive is made with python3's zipfile there.
#
# The link is static: the dynamic one wants /sys/lib/libc.dll, which the
# LiveCD's 1.44 MB ramdisk has no room for.  kos32-objcopy -O binary is
# not optional -- without it the image keeps its PE header and the system
# refuses it with no message at all.
set -eu
OUT=${1:-out}
WORK=${2:-/tmp/gork-kos}
KOS32=${KOS32:-$WORK/tc}
TC=x86_64-linux-kos32-5.4.0.7z
ISL=libisl.so.10.2.2.7z
SDK=sdk-28-10-16.7z
# the archives are plain files in the repo, not release assets
BASE=https://raw.githubusercontent.com/Egor00f/KolibriOS-gcc-toolchain-data/main
# The newlib headers and the linker script come from the kolibrios tree.
# git.kolibrios.org refuses an archive download, so it is GitHub's mirror,
# and the whole tree (166 MB) for 3.7 MB of it: fetched once into WORK.
# A commit, not a branch: the mirror's master became main on 2026-11-09,
# and a branch archive is a new tree every night -- a build that pins one
# fails its checksum the next morning.  When this one stops matching,
# update it on purpose.
REPO=https://github.com/kolibrios/kolibrios/archive/af1d6dc98049c593407d58f4ac2f20c8b377b5b0.tar.gz
REPO_SUM=9ef06c0876ea0b254d857515952c0f34df7f096c9afe45ca10dd0ab12c71c888

mkdir -p "$OUT" "$WORK"
OUT=$(cd "$OUT" && pwd)
WORK=$(cd "$WORK" && pwd)

if [ ! -x "$KOS32/x/win32/bin/kos32-gcc" ]; then
    echo "kobuild.sh: fetching the toolchain into $KOS32" >&2
    mkdir -p "$KOS32"
    for f in "$TC" "$ISL" "$SDK"; do
        [ -f "$WORK/$f" ] || curl -fsSL -o "$WORK/$f" "$BASE/$f"
    done
    7z x -y -o"$KOS32/x" "$WORK/$TC" >/dev/null
    7z x -y -o"$KOS32/isl" "$WORK/$ISL" >/dev/null
    7z x -y -o"$KOS32/sdk" "$WORK/$SDK" >/dev/null
    # the archive holds libisl.so.10.2.2 and 7z makes no symlinks
    [ -e "$KOS32/isl/libisl.so.10" ] ||
        ln -sf libisl.so.10.2.2 "$KOS32/isl/libisl.so.10"
    # cc1 wants libmpfr.so.4, which the tarball does not carry and most
    # systems no longer have (Debian ships .6): a symlink to that is enough,
    # since the newer library is source-compatible for its use.
    if [ ! -e "$KOS32/isl/libmpfr.so.4" ]; then
        for f in /usr/lib/x86_64-linux-gnu/libmpfr.so.6 /usr/lib64/libmpfr.so.6 \
                 /usr/lib/libmpfr.so.6; do
            [ -e "$f" ] && ln -sf "$f" "$KOS32/isl/libmpfr.so.4" && break
        done
    fi
    # the newlib headers and the linker script come from the kolibrios tree
    f=$WORK/kolibrios.tar.gz
    if [ ! -f "$f" ]; then
        curl -fsSL -o "$f" "$REPO"
    fi
    echo "$REPO_SUM  $f" | sha256sum -c - >/dev/null
    rm -rf "$WORK/kolibrios"
    mkdir -p "$WORK/kolibrios"
    tar xzf "$f" -C "$WORK/kolibrios" --strip-components=1 \
        --wildcards '*/contrib/sdk/sources/newlib/*'
    mkdir -p "$KOS32/src"
    rm -rf "$KOS32/src/newlib"
    cp -r "$WORK/kolibrios/contrib/sdk/sources/newlib" "$KOS32/src/newlib"
    rm -rf "$KOS32/inc"
    cp -r "$KOS32/src/newlib/libc/include" "$KOS32/inc"
fi

T=$KOS32
NB=$T/src/newlib
export LD_LIBRARY_PATH=$T/isl
CC=$T/x/win32/bin/kos32-gcc
LD=$T/x/win32/bin/kos32-ld
OC=$T/x/win32/bin/kos32-objcopy

# KolibriOS's own flags (programs/use_gcc.lua and use_newlib.lua)
CFLAGS="-Os -fno-ident -fomit-frame-pointer -fno-stack-check
        -fno-stack-protector -mno-stack-arg-probe -fno-exceptions
        -fno-asynchronous-unwind-tables -mno-ms-bitfields -march=pentium-mmx
        -D_KOLIBRI_ -DKOLIBRI -D_KOS -DSTATIC_LIBC -U_WIN32 -U__MINGW32__
        -I$T/inc -DGORK_KOLIBRI -DGORK_TUI -DGORK_NO_MCP \
        -DGORK_VERSION=\"$(sh version.sh)\""

B=$(mktemp -d "$WORK/build.XXXXXX")
trap 'rm -rf "$B"' EXIT

for c in main.c relay.c kos.c tui.c koscurses.c kosscreen.c cJSON/cJSON.c; do
    $CC -c $CFLAGS -I. -o "$B/$(basename "$c" .c).o" "$c"
done
# -lc -lgcc -lc, in that order: -lgcc alone leaves __chkstk_ms and
# __udivdi3 undefined.
# the linker says "zero vma section reloc detected" once per section on
# every link; it is harmless and there is no flag to quiet it
$LD -static -nostdlib -n --file-alignment=16 --section-alignment=16 \
    -T"$NB/static.lds" -L"$T/sdk/lib" -L"$T/x/win32/mingw32/lib" \
    --image-base 0 -o "$B/gork.pe" \
    "$B/main.o" "$B/relay.o" "$B/kos.o" "$B/tui.o" "$B/koscurses.o" \
    "$B/kosscreen.o" "$B/cJSON.o" \
    -lc -lgcc -lc 2>&1 | grep -v "zero vma section reloc" >&2 || true
$OC "$B/gork.pe" -O binary "$B/gork.kex"

ver=$(sed -n 's/^AC_INIT(\[gork\], \[\(.*\)\])/\1/p' configure.ac)
cp README.md LICENSE "$B/"
cp docs/build/kolibrios.md "$B/BUILD.md"
cat > "$B/gork.cnf" <<'CNF'
# gork on KolibriOS: the settings, beside gork.kex.  See BUILD.md.
relay = 10.0.2.2:8080
api_key =
model = claude-sonnet-4-5
CNF
rm -f "$OUT/gork-$ver-kolibrios.zip"
# python3's zipfile makes a plain archive when zip is not installed: a slim
# container has python3 and no zip, and the guest only ever sees the files
# extracted from it.
if command -v zip >/dev/null 2>&1; then
    (cd "$B" && zip -q "$OUT/gork-$ver-kolibrios.zip" gork.kex gork.cnf \
        README.md LICENSE BUILD.md)
else
    (cd "$B" && python3 -m zipfile -c "$OUT/gork-$ver-kolibrios.zip" \
        gork.kex gork.cnf README.md LICENSE BUILD.md)
fi
echo "$OUT/gork-$ver-kolibrios.zip"
