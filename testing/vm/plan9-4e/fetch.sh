#!/bin/sh
# Fetch the Plan 9 Fourth Edition CD (9p.io) into $GORK_VM/plan9-4e
# (default ~/.cache/gork-vm/plan9-4e) and build the two ISOs the installer
# needs:
#
#   plan9-serial.iso  the CD with console=0 uncommented in its embedded
#                     plan9.ini, so 9load, the installer and the TUI talk on
#                     the serial line.  plan9.iso is left untouched.
#   plan9-dist.iso    the distribution tree repacked as a Plan 9 mk9660-style
#                     ISO (p9iso.py extracts the real names and modes from
#                     the stock CD; mkp9iso.py writes the same Plan 9 System
#                     Use Area the installer's 9660srv expects).  The stock
#                     CD cannot be read by the installer's 9660srv ("bad
#                     character in file name: '3\x02'"), and a Rock Ridge
#                     rebuild trips a 9660srv NM bug on case-colliding names
#                     (c3/C3); the Plan 9 format avoids both.
set -e
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root plan9-4e)
mkdir -p "$W"

URL=https://9p.io/plan9/download/plan9.iso.bz2
# sha256 of the download and of the decompressed image (checked 2026-12-31)
SHA_BZ2=b2e49c9f4959f034fc7bf2ce43e68cc10b6cfdcffcc75fd6a51a7508828dcb00
SHA_ISO=2f4deb5d7c07683514edf7290a628ebf04d0dbdd4a70703576e315a066b306fc

vm_fetch "$URL" "$W/plan9.iso.bz2" "$SHA_BZ2"
if [ ! -f "$W/plan9.iso" ]; then
    python3 - "$W/plan9.iso.bz2" "$W/plan9.iso.part" <<'EOF'
import bz2, sys
with bz2.open(sys.argv[1], "rb") as f, open(sys.argv[2], "wb") as o:
    while True:
        b = f.read(1 << 20)
        if not b:
            break
        o.write(b)
EOF
    mv "$W/plan9.iso.part" "$W/plan9.iso"
fi
got=$(sha256sum "$W/plan9.iso" | awk '{print $1}')
[ "$got" = "$SHA_ISO" ] || vm_die "$W/plan9.iso: sha256 $got, expected $SHA_ISO"

if [ ! -f "$W/plan9-serial.iso" ]; then
    # plan9.ini is embedded twice: in the El Torito boot image and in
    # sys/lib/dist/pc/plan9.ini.cd.  Same-length edits keep the ISO valid.
    python3 - "$W/plan9.iso" "$W/plan9-serial.iso" <<'EOF'
import sys
d = bytearray(open(sys.argv[1], "rb").read())
old = b"# console=0\n# baud=9600\n"
new = b"console=0\n\n# baud=9600\n"
if d.count(old) != 2:
    sys.exit("plan9.ini.cd: expected 2 copies of the console line, found %d"
             % d.count(old))
d = d.replace(old, new)
open(sys.argv[2], "wb").write(d)
EOF
fi

if [ ! -f "$W/plan9-dist.iso" ]; then
    rm -rf "$W/extract"
    python3 "$here/p9iso.py" "$W/plan9.iso" "$W/extract"
    python3 "$here/mkp9iso.py" "$W/extract" "$W/plan9-dist.iso"
    rm -rf "$W/extract"
fi
echo "Plan 9 4e images: $W/plan9-serial.iso, $W/plan9-dist.iso"
