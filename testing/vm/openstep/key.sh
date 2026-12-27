#!/bin/sh
# Send keys to the running 86Box VM: key.sh Return Down ...  or  key.sh -t 'text'
C=gork-vm-openstep
w='w=$(xdotool search --name 86Box | head -1); xdotool windowactivate --sync $w 2>/dev/null; xdotool windowfocus --sync $w 2>/dev/null;'
if [ "$1" = -t ]; then
    shift
    podman exec "$C" sh -c "$w xdotool type --delay 120 -- \"\$0\"" "$1"
else
    podman exec "$C" sh -c "$w for k in \"\$@\"; do xdotool key --delay 150 \$k; sleep 0.3; done" sh "$@"
fi
