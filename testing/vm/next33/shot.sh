#!/bin/sh
# Screenshot of the 86Box window: shot.sh out.png  (saved under $W/shots/)
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root next33)
podman exec gork-vm-next33 sh -c "xwd -root -display :1 | convert xwd:- /w/shots/$1"
echo "$W/shots/$1"
