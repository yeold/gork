#!/bin/sh
# Insert a CD image in 86Box's CD drive through the Media menu's file
# dialog.  Usage: cd.sh /w/media/nextstep_3.3_intel.iso  (a path inside
# the container, i.e. $W/media/<name>).  The VM must be running.
# Only needed for the manual install (README.md).
C=gork-vm-next33
menu='xdotool mousemove 128 9 click 1; sleep 0.8; xdotool mousemove 200 55; sleep 0.3; xdotool mousemove 202 56; sleep 0.8'
podman exec "$C" sh -c "$menu; xdotool mousemove 547 83; sleep 0.3; xdotool click 1; sleep 2; xdotool type --delay 50 \"\$0\"; sleep 0.5; xdotool key Return; sleep 1" "$1"
echo "cd: $1"
