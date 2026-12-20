#!/bin/sh
# Fetch the SunOS 4.1.4 (Solaris 1.1.2 SPARC) VM media into
# $GORK_VM/sunos4/dl: the release ISO (archive.org solaris112sparc), the
# SS-5 PROM (andarazoroflove/sparc), and the tools built in the guest
# because SunOS 4's own cc/make/awk are too old for gork: gcc 2.95.3,
# GNU make 3.79.1, mawk 1.3.4, ncurses 5.9.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root sunos4)
D=$W/dl
mkdir -p "$D" "$W/xfer"

vm_fetch "https://archive.org/download/solaris112sparc/Solaris%201.1.2%20SPARC%20(704-4662-10)(Sun%20Microsystems,%20Inc.)(November%201994).iso" \
    "$D/sunos414.iso" \
    559c8455918029ffdaaf9890caf9f791c3a3604d2f2158793751b770593c0a3c
vm_fetch "https://raw.githubusercontent.com/andarazoroflove/sparc/HEAD/ss5.bin" \
    "$D/ss5.bin" \
    e7f40845504c65f4011278aa3e97a9810aa36775e6c199b715839fbc25eec45e
vm_fetch "https://ftp.gnu.org/gnu/gcc/gcc-2.95.3.tar.gz" \
    "$D/gcc-2.95.3.tar.gz" \
    2a950e220c2f64c4abf781be3bb6d4c472ef8b3685873e77061788df85c6d5da
vm_fetch "https://ftp.gnu.org/gnu/make/make-3.79.1.tar.gz" \
    "$D/make-3.79.1.tar.gz" \
    656e5a0f85fff8d12d4d244143f296c5b7c54b5cd090f0205ef08e26db760aa6
vm_fetch "https://archive.debian.org/debian/pool/main/m/mawk/mawk_1.3.3.orig.tar.gz" \
    "$D/mawk-1.3.3.tar.gz" \
    32649c46063d4ef0777a12ae6e9a26bcc920833d54e1abca7edb8d37481e7485
vm_fetch "https://ftp.gnu.org/gnu/ncurses/ncurses-5.9.tar.gz" \
    "$D/ncurses-5.9.tar.gz" \
    9046298fb440324c9d4135ecea7879ffed8546dd1b58e59430ea07a4633f563b
echo "SunOS 4.1.4 media in $D"
