#!/bin/sh
# Change the floppy so the guest sees a disk change: eject through 86Box's
# Media menu, overwrite vm/fd0.img, reinsert it from the image history.
# Usage: disk.sh 4.2_Install_Disk.img   (a name in media/, or an absolute path)
# The VM must be running with an image in the drive (up.sh inserts fd0.img).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root openstep)
C=gork-vm-openstep
menu='xdotool mousemove 128 9 click 1; sleep 0.8; xdotool mousemove 200 31; sleep 0.3; xdotool mousemove 202 32; sleep 0.8'
podman exec "$C" sh -c "$menu; xdotool mousemove 600 135; sleep 0.3; xdotool click 1; sleep 0.5"
case $1 in /*) src=$1 ;; *) src="$W/media/$1" ;; esac
[ -f "$src" ] || vm_die "no $src"
cat "$src" > "$W/vm/fd0.img"
podman exec "$C" sh -c "$menu; xdotool mousemove 610 109; sleep 0.3; xdotool click 1; sleep 0.5"
echo "inserted $1"
