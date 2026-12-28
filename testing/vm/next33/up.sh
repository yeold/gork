#!/bin/sh
# Boot NeXTSTEP 3.3 (Intel) in 86Box (the shared testing/vm/86box
# Containerfile image, Xvfb :1 inside the container).
#   up.sh i   fresh blank 1 GB disk and the default vm/86box.cfg
#   up.sh     boot the existing disk with its vm/86box.cfg
# The VM is the podman container gork-vm-next33; console keys go through
# key.sh (xdotool) and screenshots through shot.sh (xwd), because 86Box's
# mouse under Xvfb produces garbage pointer motion (avoid the mouse).
# COM1 is an 86Box "File (COM)" character device: the guest writing to
# /dev/ttya lands in $W/ser.out (4 KB stdio blocks), which provision.sh
# reads; the serial SETUP section of 86box.cfg says so.
set -e
here=$(cd "$(dirname "$0")" && pwd)
VM_IMAGE=${VM_IMAGE:-gork-vm-86box}
. "$here/../lib/vm.sh"
W=$(vm_root next33)
M=$W/media
B=$W/86box
[ -x "$B/squashfs-root/AppRun" ] && [ -f "$M/nextstep_3.3_intel.iso" ] || \
    vm_die "no NeXTSTEP media or 86Box in $W: run $here/fetch.sh first"
command -v podman >/dev/null 2>&1 || vm_die "86Box runs in podman (testing/vm/86box/Containerfile)"
mkdir -p "$W/vm/nvr" "$W/img" "$W/xfer" "$W/shots" "$W/tools"
cp "$here/key.sh" "$here/shot.sh" "$here/waitscreen.sh" "$here/disk.sh" \
   "$here/close.py" "$W/tools/"

if [ "$1" = i ]; then
    rm -f "$W/img/ns33.img"
    cp "$here/86box.cfg" "$W/vm/86box.cfg"
    shift
fi
[ -f "$W/img/ns33.img" ] || vm_die "no $W/img/ns33.img: run up.sh i (and install NeXTSTEP per README.md)"
[ -f "$W/vm/86box.cfg" ] || cp "$here/86box.cfg" "$W/vm/86box.cfg"

# The CD paths and the serial File (COM) keys are lost when 86Box saves a
# config whose image was missing: make sure they are all there before boot.
python3 - "$W/vm/86box.cfg" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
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
ensure("[Floppy and CD-ROM drives]", [
    ("cdrom_01_image_path", "../media/developer.iso"),
    ("cdrom_01_parameters", "1, scsi"), ("cdrom_01_scsi_location", "0:06"),
    ("cdrom_02_image_path", "../media/data.iso"),
    ("cdrom_02_parameters", "1, scsi"), ("cdrom_02_scsi_location", "0:05"),
    ("fdd_01_check_bpb", "0"), ("fdd_01_type", "35_2hd"), ("fdd_02_type", "none")])
ensure("[Ports (COM & LPT)]", [("serial1_enabled", "1"), ("serial1_device", "file")])
ensure("[File (COM) #1]", [("path", "/w/ser.out"), ("append", "0"),
                           ("input_path", "/w/ser.in"), ("input_loop", "0")])
open(p, "w").write("\n".join(lines) + "\n")
PY
# 86Box pops an error dialog (and pauses) when the File (COM) input file is missing
: >> "$W/ser.in"

if ! podman image exists "$VM_IMAGE" 2>/dev/null; then
    echo "vm: building $VM_IMAGE"
    podman build -q -t "$VM_IMAGE" -f "$here/../86box/Containerfile" "$here/../86box" >/dev/null
fi

# close an old instance the way its window's close button would, so NVRAM
# and the config are written back
if podman container exists gork-vm-next33 2>/dev/null; then
    if podman ps --format '{{.Names}}' | grep -qx gork-vm-next33; then
        podman exec gork-vm-next33 python3 /w/tools/close.py >/dev/null 2>&1 || true
        i=0
        while [ "$i" -lt 20 ]; do
            podman ps --format '{{.Names}}' | grep -qx gork-vm-next33 || break
            sleep 1
            i=$((i + 1))
        done
    fi
    podman rm -f gork-vm-next33 >/dev/null 2>&1 || true
    i=0
    while podman container exists gork-vm-next33 2>/dev/null; do
        i=$((i + 1))
        [ "$i" -gt 20 ] && break
        sleep 0.5
    done
fi
newnvr=0
[ -f "$W/vm/nvr/p55t2p4.nvr" ] || newnvr=1

podman run -d --rm --replace --init --name gork-vm-next33 \
    -v "$B:/86box:Z" -v "$W:/w:Z" \
    -e QT_QPA_PLATFORM=xcb -e DISPLAY=:1 "$VM_IMAGE" \
    sh -c 'Xvfb :1 -screen 0 1024x768x24 -extension Composite >/dev/null 2>&1 & sleep 2; cd /w/vm && exec /86box/squashfs-root/AppRun -N -R /86box/roms/roms-6.0 -P /w/vm -L /w/vm/86box.log' >/dev/null
i=0
while [ "$i" -lt 60 ]; do
    if podman exec gork-vm-next33 sh -c 'xdotool search --name 86Box >/dev/null 2>&1'; then
        if [ "$newnvr" = 1 ]; then
            # first boot: the Award BIOS stops at "CMOS checksum error -
            # Defaults loaded. Press F1 to continue"
            j=0
            while [ "$j" -lt 10 ]; do
                sleep 2
                podman exec gork-vm-next33 sh -c 'w=$(xdotool search --name 86Box | head -1); xdotool windowactivate --sync $w 2>/dev/null; xdotool windowfocus --sync $w 2>/dev/null; xdotool key F1' >/dev/null 2>&1 || true
                j=$((j + 1))
            done
        fi
        echo "vm: 86Box is up at $W (container gork-vm-next33)"
        exit 0
    fi
    sleep 0.5
    i=$((i + 1))
done
vm_die "86Box did not open its window (see $W/vm/86box.log)"
