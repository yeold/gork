#!/bin/sh
# Fetch the AIX 4.3.3 for PReP ready-made image and the files it needs to
# boot into $GORK_VM/aix43/dl (archive.org item aix433_qemu, md5s in the
# item): disk0.vmdk.7z (a pre-installed AIX 4.3.3, root without a
# password, gcc 2.8.1 as /usr/local/bin/xgcc and xlC 1.3), the 40p Open
# Firmware ROM (serial console), a pcnet driver floppy image and the
# patched qemu-system-ppc 3.0.92 the image boots under (stock QEMU 11
# does not get past the boot on 40p).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root aix43)
D=$W/dl
mkdir -p "$D" "$W/xfer"
base=https://archive.org/download/aix433_qemu
vm_fetch "$base/disk0.vmdk.7z" "$D/disk0.vmdk.7z" \
    5b11a5d1ce2934e63bbff28d4fd3843a04c343a63049e8f8c4a8569719fcd690
vm_fetch "$base/q40pofw-serial.rom" "$D/q40pofw-serial.rom" \
    4a98bca4ab2149e2fe9e7cffb2215c04e2451f30d2e1cff173086908cb94fd17
vm_fetch "$base/efi-pcnet.rom" "$D/efi-pcnet.rom" \
    6fe6a84fbbc309c64a5f59f3c8c06b930e3b4d5b9f19407e6f43712479f0b238
vm_fetch "$base/pcnet-aix.iso" "$D/pcnet-aix.iso" \
    1f1cd2998fb24ea6c4697f5f3be886667a73d249b786666a6048dfa885e78b51
vm_fetch "$base/qemu-system-ppc" "$D/qemu-system-ppc" \
    da447140e924ea278bf26042eb6fbaddafe717849981fcbea5239bde3d9fead7
chmod +x "$D/qemu-system-ppc"
if [ ! -f "$D/disk0.vmdk" ] || [ "$D/disk0.vmdk.7z" -nt "$D/disk0.vmdk" ]; then
    if command -v 7z >/dev/null 2>&1; then
        7z x -y -o"$D" "$D/disk0.vmdk.7z" >/dev/null
    else
        vm_image
        podman run --rm -v "$D:/d:z" "$VM_IMAGE" \
            7z x -y -o/d /d/disk0.vmdk.7z >/dev/null
    fi
fi
echo "AIX 4.3.3 image: $D/disk0.vmdk"
