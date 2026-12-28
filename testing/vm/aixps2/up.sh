#!/bin/sh
# Boot AIX PS/2 1.3 in 86Box (an emulated IBM PS/2 Model 80: 386DX/20,
# 8 MB, a 200 MB ESDI disk; the shared testing/vm/86box Containerfile
# image, Xvfb :1 inside the container).
#   up.sh i   fresh blank 200 MB ESDI disk, the default vm/86box.cfg and
#             the configuration NVRAM from nvr/
#   up.sh     boot the existing disk with its vm/86box.cfg
# The VM is the podman container gork-vm-aixps2; console keys go through
# key.sh (xdotool) and screenshots through shot.sh (xwd), because 86Box's
# mouse under Xvfb produces garbage pointer motion (avoid the mouse).
# Never warm-reset the PS/2: it hangs on a blank screen; stop (close.py)
# and start again.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
. "$here/../lib/vm.sh"
W=$(vm_root aixps2)
M=$W/media
B=$W/86box
[ -x "$B/squashfs-root/AppRun" ] && [ -d "$M/IBM AIX-PS2 1.3 (3.5)" ] || \
    vm_die "no AIX PS/2 media or 86Box in $W: run $here/fetch.sh first"
command -v podman >/dev/null 2>&1 || vm_die "86Box runs in podman (testing/vm/86box/Containerfile)"
mkdir -p "$W/vm/nvr" "$W/img" "$W/xfer" "$W/shots" "$W/tools"
cp "$here/key.sh" "$here/shot.sh" "$here/waitscreen.sh" "$here/disk.sh" \
   "$here/close.py" "$W/tools/"

if [ "$1" = i ]; then
    rm -f "$W/img/aix.img"
    truncate -s 206438400 "$W/img/aix.img" 2>/dev/null || \
        dd if=/dev/zero of="$W/img/aix.img" bs=512 count=403200 2>/dev/null
    cp "$here/86box.cfg" "$W/vm/86box.cfg"
    rm -rf "$W/vm/nvr"
    mkdir -p "$W/vm/nvr"
    shift
fi
[ -f "$W/img/aix.img" ] || vm_die "no $W/img/aix.img: run up.sh i (and install AIX PS/2 per README.md)"
[ -f "$W/vm/86box.cfg" ] || cp "$here/86box.cfg" "$W/vm/86box.cfg"
if [ ! -f "$W/vm/nvr/ibmps2_m80.nvr" ]; then
    cp "$here/nvr/"* "$W/vm/nvr/"
fi

# 86Box saves fdd_01_fn into the cfg when a floppy was in the drive, and
# the PS/2 then boots the floppy and hangs: drop it before every start.
# The disk path and floppy drive settings can also be lost when 86Box
# saves a config whose image was missing: make sure they are there.
python3 - "$W/vm/86box.cfg" <<'PY'
import sys
p = sys.argv[1]
lines = [l for l in open(p).read().splitlines() if not l.strip().startswith("fdd_01_fn")]
def ensure(hdr, pairs):
    global lines
    if hdr not in lines:
        lines += ["", hdr]
        i = len(lines) - 1
    else:
        i = lines.index(hdr)
    j = i + 1
    have = {}
    while j < len(lines) and not lines[j].startswith("[") and lines[j].strip() != "":
        if "=" in lines[j]:
            have[lines[j].split("=", 1)[0].strip()] = j
        j += 1
    for k, v in pairs:
        if k not in have:
            lines.insert(j, "%s = %s" % (k, v))
            j += 1
ensure("[Hard disks]", [("hdd_01_esdi_channel", "0"), ("hdd_01_fn", "../img/aix.img"),
                        ("hdd_01_parameters", "63, 16, 400, 0, esdi")])
ensure("[Floppy and CD-ROM drives]", [("fdd_01_check_bpb", "0"),
    ("fdd_01_image_history_01", "fd0.img"), ("fdd_01_type", "35_2hd"), ("fdd_02_type", "none")])
open(p, "w").write("\n".join(lines) + "\n")
PY
[ -f "$W/vm/fd0.img" ] || dd if=/dev/zero of="$W/vm/fd0.img" bs=512 count=2880 2>/dev/null

if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
    echo "vm: building $VM_IMAGE"
    podman build -q -t "$VM_IMAGE" -f "$here/../86box/Containerfile" "$here/../86box" >/dev/null
fi

# close an old instance the way its window's close button would, so NVRAM
# and the config are written back
if podman container exists gork-vm-aixps2 2>/dev/null; then
    if podman ps --format '{{.Names}}' | grep -qx gork-vm-aixps2; then
        podman exec gork-vm-aixps2 python3 /w/tools/close.py >/dev/null 2>&1 || true
        i=0
        while [ "$i" -lt 20 ]; do
            podman ps --format '{{.Names}}' | grep -qx gork-vm-aixps2 || break
            sleep 1
            i=$((i + 1))
        done
    fi
    podman rm -f gork-vm-aixps2 >/dev/null 2>&1 || true
    i=0
    while podman container exists gork-vm-aixps2 2>/dev/null; do
        i=$((i + 1))
        [ "$i" -gt 20 ] && break
        sleep 0.5
    done
fi

try_start() {
    podman run -d --rm --replace --init --name gork-vm-aixps2 \
        -v "$B:/86box:Z" -v "$W:/w:Z" \
        -e QT_QPA_PLATFORM=xcb -e DISPLAY=:1 "$VM_IMAGE" \
        sh -c 'Xvfb :1 -screen 0 1024x768x24 -extension Composite >/dev/null 2>&1 & sleep 2; cd /w/vm && exec /86box/squashfs-root/AppRun -N -R /86box/roms/roms-6.0 -P /w/vm -L /w/vm/86box.log' >/dev/null 2>&1
    i=0
    while [ "$i" -lt 90 ]; do
        if podman exec gork-vm-aixps2 sh -c 'xdotool search --name 86Box >/dev/null 2>&1' 2>/dev/null; then
            return 0
        fi
        sleep 0.5
        i=$((i + 1))
    done
    return 1
}
i=0
while ! try_start; do
    i=$((i + 1))
    [ "$i" -ge 3 ] && vm_die "86Box did not open its window (see $W/vm/86box.log)"
    podman rm -f gork-vm-aixps2 >/dev/null 2>&1 || true
    sleep 2
done
echo "vm: 86Box is up at $W (container gork-vm-aixps2)"
