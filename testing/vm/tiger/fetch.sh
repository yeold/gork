#!/bin/sh
# Fetch the Mac OS X 10.4 Tiger (PowerPC) retail DVD (with Xcode 2):
# archive.org item 691-5305-A2ZMac_OS_X_v10.4_Tiger._Includes_Xcode_2._Install_Disc_2005_DVD,
# the .toast is a raw 2.8 GB image.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root tiger)
D=$W/dl
mkdir -p "$D" "$W/shots" "$W/xfer"

vm_fetch "https://archive.org/download/691-5305-A2ZMac_OS_X_v10.4_Tiger._Includes_Xcode_2._Install_Disc_2005_DVD/691-5305-A%2C2Z%2CMac%20OS%20X%20v10.4%20Tiger.%20Includes%20Xcode%202.%20Install%20Disc_2005%20%28DVD%29.toast" \
    "$D/tiger.toast" \
    ebc0b6703ae19455308f01614f35e0a6dcca2dbba6ceab19f1d48bddaa45d90d
echo "Mac OS X 10.4 media in $W"
