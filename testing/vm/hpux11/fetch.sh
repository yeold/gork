#!/bin/sh
# Fetch the four HP-UX 11i v1 (11.11) September 2005 Mission Critical
# Operating Environment CDs from archive.org.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root hpux11)
D=$W/dl
base=https://archive.org/download/hp-ux-11i-version-1-mission-critical-operating-environment-sept-2005
mkdir -p "$D" "$W/xfer"
vm_fetch "$base/B7994-10044_SEPT-2005_CD-1-of-4.iso" "$D/cd1.iso" \
    d5957072b288295dab68832f7772db2d14fc4e1e2cc8068fe5854d313969c341
vm_fetch "$base/B7994-10045_SEPT-2005_CD-2-of-4.iso" "$D/cd2.iso" \
    93412114b6bdcfcce0fc215109d0e7a9ad88fddab48e6bda2577a3bb9563aa5a
vm_fetch "$base/B7994-10046_SEPT-2005_CD-3-of-4.iso" "$D/cd3.iso" \
    b3913a1ec6f629e2b29135e0cac2e7903fa74a6bb9bc4758b29703f46c2afcd2
vm_fetch "$base/B7994-10047_SEPT-2005_CD-4-of-4.iso" "$D/cd4.iso" \
    76a38b6dc04eab2ad665e7d3e1a6c1e85f2edf8e4218ca77eadafa1457681d70
echo "HP-UX 11.11 media in $D"
