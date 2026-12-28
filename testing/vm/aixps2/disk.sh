#!/bin/sh
# Change the floppy in drive A so the guest sees a disk change:
# eject through 86Box's Media menu, overwrite vm/fd0.img, reinsert it from
# the image history.  Usage: disk.sh <name.img in media/IBM AIX-PS2 1.3 (3.5)/>
# (or an absolute path).  Needed for the manual install (README.md).
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root aixps2)
C=gork-vm-aixps2
menu='xdotool mousemove 128 9 click 1; sleep 0.8; xdotool mousemove 200 31; sleep 0.3; xdotool mousemove 202 32; sleep 0.8'
podman exec "$C" sh -c "$menu; xdotool mousemove 520 134; sleep 0.3; xdotool click 1; sleep 0.5"
case $1 in
    /*) src=$1 ;;
    *)  src="$W/media/IBM AIX-PS2 1.3 (3.5)/$1" ;;
esac
[ -f "$src" ] || vm_die "no $src"
cat "$src" > "$W/vm/fd0.img"
podman exec "$C" sh -c "$menu; xdotool mousemove 560 109; sleep 0.3; xdotool click 1; sleep 0.5"
echo "inserted $1"
