#!/bin/sh
# Put gork into a running OS/2 Warp 3 Connect VM (text-mode CMD prompt),
# unpack EMX 0.9d fix 04 and PDCurses 3.4 from an xfer ISO, build gork
# with EMX gcc 2.8.1 and run the checks against the fake API and fake
# MCP server.
#
#   testing/vm/os2w3/fetch.sh           media into $GORK_VM/os2w3/dl, once
#   testing/vm/os2w3/up.sh i            blank disk, boot Disk0.img (installer)
#   testing/vm/os2w3/install.py         install, network fix, text CMD prompt
#   testing/vm/os2w3/up.sh              boot the installed disk (boot c)
#   testing/vm/os2w3/provision.sh       EMX, PDCurses, gork, checks
#
# The guest has no shell: commands are typed on the VGA text console with
# console.py (lib/vmcon.py, retyping a line until its echo appears, since
# CMD.EXE drops keys).  The fake API (fakeos2.py, port 8099) and the fake
# MCP server (testing/fakemcp.py --http 10530) run beside QEMU, where
# 10.0.2.2 reaches them: with podman that is `podman exec -d gork-vm-os2w3`.
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
. "$here/../lib/vm.sh"
export GORK_VM_OS2W3=${GORK_VM_OS2W3:-$(vm_root os2w3)}
export GORK_VM=${GORK_VM:-$(dirname "$GORK_VM_OS2W3")}
W=$GORK_VM_OS2W3
D=$W/dl
X=$W/xfer
TAR=${1:-${VM_TARBALL:-}}
POD="gork-vm-os2w3"

[ -f "$D/Installation.iso" ] || \
    vm_die "no media in $D: run $here/fetch.sh first"
[ -f "$D/PDCurses-3.4.tar.gz" ] || vm_die "no $D/PDCurses-3.4.tar.gz: run $here/fetch.sh"
[ -d "$D/PDCurses-3.4" ] || tar xzf "$D/PDCurses-3.4.tar.gz" -C "$D"
mkdir -p "$W/shots" "$W/tools" "$X"

C() { python3 "$here/console.py" "$1" "${2:-180}"; }
M() { python3 "$here/../lib/mon.py" "$W" "$@"; }

if ! python3 "$here/console.py" --screen 2>/dev/null | grep -q '^\[C:'; then
    echo "== boot the installed OS/2 Warp 3 (text-mode CMD prompt)"
    "$here/up.sh"
    i=0
    until python3 "$here/console.py" --screen 2>/dev/null | grep -q '^\[C:'; do
        i=$((i + 1))
        [ "$i" -gt 180 ] && vm_die "no C:\\ prompt on the VGA screen"
        sleep 1
    done
fi
echo "== OS/2 text console up"

echo "== xfer tree: EMX, PDCurses, gork, startup.cmd"
rm -rf "$X"
mkdir -p "$X/pdcurses" "$X/gork/cJSON"
python3 - "$D" "$X" <<'EOF'
import os, sys, zipfile
d, x = sys.argv[1], sys.argv[2]
for z in ("emxrt.zip", "emxdev1.zip", "emxdev2.zip", "gnudev1.zip",
          "gnudev2.zip", "bsddev.zip", "emxfix04.zip"):
    with zipfile.ZipFile(os.path.join(d, "emx", z)) as f:
        f.extractall(x)
print("emx files:", sum(len(fs) for _, _, fs in os.walk(os.path.join(x, "emx"))))
EOF
cp -a "$D/PDCurses-3.4/." "$X/pdcurses/"
if [ -n "$TAR" ]; then
    rm -rf "$X/src"; mkdir -p "$X/src"
    tar xf "$TAR" -C "$X/src"
    src=$X/src
else
    src=$repo
fi
cp "$src/main.c" "$src/relay.c" "$src/relay.h" "$src/tui.c" "$src/tui.h" \
   "$src/mcp.c" "$src/mcp.h" "$src/acp.h" "$src/a2a.h" "$src/serline.h" \
   "$src/ip.h" "$src/port.h" "$X/gork/"
cp "$src/cJSON/cJSON.c" "$src/cJSON/cJSON.h" "$X/gork/cJSON/"
cp "$here/fakeos2.py" "$repo/testing/fakemcp.py" "$W/tools/"
cp "$here/startup.cmd" "$X/startup.cmd"
printf 'relay = 10.0.2.2:8099\napi_key = x\nmodel = test\n' > "$X/gork.cnf"
printf '{"mcpServers": {"fake": {"url": "http://10.0.2.2:10530/mcp"}}}\n' > "$X/mcp.json"

if command -v genisoimage >/dev/null 2>&1; then
    genisoimage -quiet -o "$W/xfer.iso" "$X"
else
    VM_IMAGE=${VM_IMAGE:-gork-vm-os2w3-qemu}
    podman run --rm -v "$W:/vm:z" "$VM_IMAGE" \
        genisoimage -quiet -o /vm/xfer.iso /vm/xfer
fi

echo "== swap the Installation CD (D:) for the xfer ISO"
case $(vm_mode) in
podman) xiso=/vm/xfer.iso ;;
*)      xiso=$W/xfer.iso ;;
esac
M change ide1-cd0 "$xiso" >/dev/null
sleep 2

echo "== copy EMX, PDCurses and gork from D: to C:"
for d in emx pdcurses gork; do C "mkdir c:\\$d" 30 >/dev/null || true; done
C 'xcopy d:\emx c:\emx /s /e' 300 | tail -2
C 'xcopy d:\pdcurses c:\pdcurses /s /e' 120 | tail -2
C 'xcopy d:\gork c:\gork /s /e' 120 | tail -2
C 'copy d:\startup.cmd c:\startup.cmd' 30 >/dev/null
C 'copy d:\gork.cnf c:\gork.cnf' 30 >/dev/null
C 'mkdir c:\home' 30 >/dev/null || true
C 'mkdir c:\home\.gork' 30 >/dev/null || true
C 'copy d:\mcp.json c:\home\.gork\mcp.json' 30 >/dev/null

echo "== build PDCurses 3.4 for OS/2 (gcc 2.8.1, -x c for upper-case names)"
C 'SET BEGINLIBPATH=C:\EMX\DLL' 30 >/dev/null
C 'SET PATH=C:\EMX\BIN;%PATH%' 30 >/dev/null
C 'SET C_INCLUDE_PATH=C:/EMX/INCLUDE' 30 >/dev/null
C 'SET LIBRARY_PATH=C:/EMX/LIB' 30 >/dev/null
C 'cd c:\pdcurses\os2' 30 >/dev/null
C 'gcc -x c -O2 -I.. -c ..\pdcurses\*.c *.c' 600 >/dev/null
C 'ar rc pdcurses.a *.o' 120 >/dev/null

echo "== build gork (EMX gcc, PDCurses, -DGORK_NO_ACP: no acp.c on OS/2)"
C 'cd c:\gork' 30 >/dev/null
t=$(C 'gcc -O -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -Ic:/pdcurses -o gork.exe main.c relay.c tui.c mcp.c cJSON/cJSON.c c:/pdcurses/os2/pdcurses.a -lsocket' 900)
echo "$t" | tail -4
echo "$t" | grep -qi 'error\|undefined\|cannot' && vm_die "gork build failed"
C 'dir gork.exe' 30 | tail -4

echo "== fake API (8099) and fake MCP (10530) beside QEMU"
start_server() {
    case $(vm_mode) in
    podman)
        podman exec -d "$POD" python3 "/vm/tools/$1" $2 ;;
    host)
        (setsid python3 "$W/tools/$1" $2 >"$W/$1.log" 2>&1 </dev/null &) ;;
    esac
}
start_server fakeos2.py ""
start_server fakemcp.py "--http 10530"
sleep 2

echo "== test directory C:\\T"
C 'mkdir c:\t' 30 >/dev/null || true
C 'mkdir c:\t\sub' 30 >/dev/null || true
C 'echo one>c:\t\sub\in.txt' 30 >/dev/null
C 'echo two>>c:\t\sub\in.txt' 30 >/dev/null
C 'SET GORK_CONFIG=c:\gork.cnf' 30 >/dev/null
C 'SET GORK_ALLOW_RUN=1' 30 >/dev/null
C 'SET HOME=c:\home' 30 >/dev/null
C 'cd c:\t' 30 >/dev/null

echo "== check: batch with every tool call, run_command, path rules"
t=$(C 'c:\gork\gork.exe go' 300)
echo "$t" | tail -20
for pat in 'Working\.' '\[tool\] read_file' '\[tool\] write_file' \
           '\[tool\] edit_file' '\[tool\] list_dir' '\[tool\] run_command' \
           '\[run\] echo hello' 'PONG from the fake API'; do
    echo "$t" | grep -q "$pat" || vm_die "batch check: missing $pat"
done
t=$(C 'type out.txt' 30)
echo "$t" | grep -q '^a$' && echo "$t" | grep -q '^b$' || vm_die "out.txt wrong"
t=$(C 'type sub\in.txt' 30)
echo "$t" | grep -q '^1$' && echo "$t" | grep -q '^2$' || vm_die "edit_file wrong"
C 'dir c:\escape.txt' 30 | grep -q 'cannot find' || vm_die "path escape was not refused"
echo "   batch: ok"

echo "== check: MCP over HTTP (mcp.json, fakemcp)"
t=$(C 'c:\gork\gork.exe m1' 180)
echo "$t" | tail -5
echo "$t" | grep -q '\[tool\] mcp__fake__echo' || vm_die "MCP check: no tool call"
echo "$t" | grep -q 'PONG from the fake API' || vm_die "MCP check: no answer"
echo "   MCP: ok"

echo "== check: TUI (trust prompt, /quit)"
C 'del c:\home\.gork\trusted' 30 >/dev/null 2>&1 || true
python3 - "$here" <<'EOF'
import os, re, sys, time
sys.path.insert(0, sys.argv[1])
from console import Os2
c = Os2()
c.typ("c:\\gork\\gork.exe")
time.sleep(0.4)
c.key("ret")
t0 = time.time()
trusted = False
while time.time() - t0 < 90:
    t = c.screen()
    if "Trust this directory?" in t:
        c.typ("y")
        time.sleep(0.3)
        c.key("ret")
        trusted = True
        break
    if "gork 1.7" in t:
        break
    time.sleep(0.5)
else:
    print(c.screen()); sys.exit("TUI: no trust prompt or header")
t0 = time.time()
while time.time() - t0 < 30:
    if "gork 1.7" in c.screen():
        break
    time.sleep(0.5)
else:
    print(c.screen()); sys.exit("TUI: no header")
print("   trust prompt:", trusted)
c.typ("/quit")
time.sleep(0.4)
c.key("ret")
c.wait(r"\[C:", 30)
print("   TUI: ok")
EOF

echo "provision: all OS/2 Warp 3 checks passed"
