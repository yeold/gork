#!/bin/sh
# Build the HP-UX 10.20 cross compiler (gcc 12.4, target
# hppa1.1-hp-hpux10.20) in $GORK_VM/hpux10/cross.
#
# gcc 12 is the last release that targets 32-bit HP-UX.  Only the
# compiler is built (all-gcc, --without-headers): HP-UX's own as and ld
# assemble and link inside the guest, and the system headers are copied
# out of the installed guest into $W/sysroot by provision.sh.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root hpux10)
D=$W/dl
GCCV=12.4.0
GCC=gcc-$GCCV
TARGET=hppa1.1-hp-hpux10.20
mkdir -p "$D"
vm_fetch "https://ftp.gnu.org/gnu/gcc/gcc-$GCCV/$GCC.tar.xz" \
    "$D/$GCC.tar.xz" \
    704f652604ccbccb14bdabf3478c9511c89788b12cb3bbffded37341916a9175
[ -x "$W/cross/bin/$TARGET-gcc" ] && exit 0

if command -v podman >/dev/null 2>&1; then
    podman image exists gork-hpux10-cross 2>/dev/null || \
        podman build -q -t gork-hpux10-cross -f "$here/Containerfile.cross" "$here" >/dev/null
    echo "vm: building $TARGET-gcc in gork-hpux10-cross (about 15 minutes)"
    podman run --rm -v "$W:/b:z" -w /b gork-hpux10-cross sh -c "
        set -e
        [ -d /b/$GCC ] || tar xf /b/dl/$GCC.tar.xz -C /b
        mkdir -p /b/build10
        cd /b/build10
        CXX='g++ -std=gnu++14' /b/$GCC/configure --target=$TARGET \
            --enable-obsolete --enable-languages=c \
            --without-headers --without-gnu-as --without-gnu-ld \
            --disable-shared --disable-threads --disable-nls \
            --prefix=/b/cross
        make all-gcc -j\$(nproc)
        make install-gcc
    "
else
    [ -d "$W/$GCC" ] || tar xf "$D/$GCC.tar.xz" -C "$W"
    mkdir -p "$W/build10"
    (cd "$W/build10" && \
        CXX="g++ -std=gnu++14" "$W/$GCC/configure" --target=$TARGET \
            --enable-obsolete --enable-languages=c \
            --without-headers --without-gnu-as --without-gnu-ld \
            --disable-shared --disable-threads --disable-nls \
            --prefix="$W/cross" && \
        make all-gcc -j"$(nproc)" && make install-gcc)
fi
[ -x "$W/cross/bin/$TARGET-gcc" ] || vm_die "the cross compiler was not installed"
echo "cross compiler: $W/cross/bin/$TARGET-gcc"
